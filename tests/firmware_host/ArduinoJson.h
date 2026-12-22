// Small subset of the ArduinoJson 6 API, enough to run the arm sketch on a PC.
#pragma once
#include "Arduino.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

namespace hostjson {
struct Node {
  enum Kind { NUL, BOOL, NUMBER, STRING, ARRAY, OBJECT } kind = NUL;
  bool boolean = false;
  double number = 0;
  std::string text;
  std::vector<std::shared_ptr<Node>> items;
  std::vector<std::pair<std::string, std::shared_ptr<Node>>> members;
};
using Ref = std::shared_ptr<Node>;

struct Parser {
  const char *p, *end;
  bool ok = true;
  void space() { while (p < end && strchr(" \t\r\n", *p)) ++p; }
  bool eat(char c) { space(); if (p < end && *p == c) { ++p; return true; } return false; }
  std::string str() {
    std::string out;
    while (p < end && *p != '"') { if (*p == '\\') ++p; if (p < end) out += *p++; }
    if (p < end) ++p; else ok = false;
    return out;
  }
  bool word(const char *w) {
    size_t n = strlen(w);
    if (static_cast<size_t>(end - p) < n || strncmp(p, w, n)) return false;
    p += n;
    return true;
  }
  Ref value() {
    auto n = std::make_shared<Node>();
    space();
    if (eat('{')) {
      n->kind = Node::OBJECT;
      if (eat('}')) return n;
      do {
        if (!eat('"')) { ok = false; return n; }
        std::string key = str();
        if (!eat(':')) { ok = false; return n; }
        n->members.push_back({key, value()});
      } while (ok && eat(','));
      if (!eat('}')) ok = false;
    } else if (eat('[')) {
      n->kind = Node::ARRAY;
      if (eat(']')) return n;
      do n->items.push_back(value()); while (ok && eat(','));
      if (!eat(']')) ok = false;
    } else if (eat('"')) {
      n->kind = Node::STRING;
      n->text = str();
    } else if (word("true")) {
      n->kind = Node::BOOL;
      n->boolean = true;
    } else if (word("false")) {
      n->kind = Node::BOOL;
    } else if (!word("null")) {
      std::string raw(p, end);
      char *stop = nullptr;
      n->kind = Node::NUMBER;
      n->number = strtod(raw.c_str(), &stop);
      if (stop == raw.c_str()) ok = false;
      p += stop - raw.c_str();
    }
    return n;
  }
};

inline std::string dump(const Node &n) {
  switch (n.kind) {
    case Node::BOOL: return n.boolean ? "true" : "false";
    case Node::NUMBER: { char b[32]; snprintf(b, sizeof(b), "%.9g", n.number); return b; }
    case Node::STRING: return "\"" + n.text + "\"";
    case Node::ARRAY: {
      std::string s = "[";
      for (auto &i : n.items) s += (s.size() > 1 ? "," : "") + dump(*i);
      return s + "]";
    }
    case Node::OBJECT: {
      std::string s = "{";
      for (auto &m : n.members) s += (s.size() > 1 ? ",\"" : "\"") + m.first + "\":" + dump(*m.second);
      return s + "}";
    }
    default: return "null";
  }
}
}  // namespace hostjson

class JsonVariantConst {
 public:
  JsonVariantConst(hostjson::Ref n = nullptr) : n_(n ? n : std::make_shared<hostjson::Node>()) {}
  JsonVariantConst operator[](const char *key) const {
    for (auto &m : n_->members) if (m.first == key) return m.second;
    return {};
  }
  JsonVariantConst operator[](int i) const {
    return i >= 0 && i < static_cast<int>(n_->items.size()) ? JsonVariantConst(n_->items[i]) : JsonVariantConst();
  }
  size_t size() const { return n_->items.size(); }
  bool isNull() const { return n_->kind == hostjson::Node::NUL; }
  template <typename T> T as() const {
    if constexpr (std::is_same<T, bool>::value) return n_->boolean || n_->number != 0;
    else if constexpr (std::is_arithmetic<T>::value) return static_cast<T>(n_->number);
    else if constexpr (std::is_same<T, const char *>::value) return n_->kind == hostjson::Node::STRING ? n_->text.c_str() : nullptr;
    else return T(n_);
  }
  const char *operator|(const char *d) const { return n_->kind == hostjson::Node::STRING ? n_->text.c_str() : d; }
  bool operator|(bool d) const { return n_->kind == hostjson::Node::BOOL ? n_->boolean : d; }
  int operator|(int d) const { return n_->kind == hostjson::Node::NUMBER ? static_cast<int>(n_->number) : d; }
  float operator|(float d) const { return n_->kind == hostjson::Node::NUMBER ? static_cast<float>(n_->number) : d; }

 protected:
  hostjson::Ref n_;
};

class JsonArrayConst : public JsonVariantConst {
 public:
  using JsonVariantConst::JsonVariantConst;
  JsonArrayConst(const JsonVariantConst &v) : JsonVariantConst(v) {}
  std::vector<JsonVariantConst> all() const { return {n_->items.begin(), n_->items.end()}; }
  struct Iterator {
    hostjson::Ref n;
    size_t i;
    JsonVariantConst operator*() const { return n->items[i]; }
    Iterator &operator++() { ++i; return *this; }
    bool operator!=(const Iterator &o) const { return i != o.i; }
  };
  Iterator begin() const { return {n_, 0}; }
  Iterator end() const { return {n_, n_->items.size()}; }
};

class JsonVariant : public JsonVariantConst {
 public:
  using JsonVariantConst::JsonVariantConst;
  void operator=(const char *v) { n_->kind = hostjson::Node::STRING; n_->text = v; }
  void operator=(bool v) { n_->kind = hostjson::Node::BOOL; n_->boolean = v; }
  void operator=(int v) { n_->kind = hostjson::Node::NUMBER; n_->number = v; }
  void operator=(float v) { n_->kind = hostjson::Node::NUMBER; n_->number = v; }
};

class JsonArray : public JsonVariantConst {
 public:
  using JsonVariantConst::JsonVariantConst;
  void add(double v) {
    auto item = std::make_shared<hostjson::Node>();
    item->kind = hostjson::Node::NUMBER;
    item->number = v;
    n_->items.push_back(item);
  }
};

class JsonObject : public JsonVariantConst {
 public:
  using JsonVariantConst::JsonVariantConst;
  JsonVariant operator[](const char *key) {
    n_->kind = hostjson::Node::OBJECT;
    for (auto &m : n_->members) if (m.first == key) return m.second;
    n_->members.push_back({key, std::make_shared<hostjson::Node>()});
    return n_->members.back().second;
  }
  JsonObject createNestedObject(const char *key) {
    (*this)[key];
    hostjson::Ref child = n_->members.back().second;
    child->kind = hostjson::Node::OBJECT;
    return child;
  }
  JsonArray createNestedArray(const char *key) {
    (*this)[key];
    hostjson::Ref child = n_->members.back().second;
    child->kind = hostjson::Node::ARRAY;
    return child;
  }
  hostjson::Ref &node() { return n_; }
};

template <size_t N> class StaticJsonDocument : public JsonObject {};
typedef bool DeserializationError;

template <size_t N>
bool deserializeJson(StaticJsonDocument<N> &doc, const uint8_t *data, int length) {
  const char *text = reinterpret_cast<const char *>(data);
  hostjson::Parser parser{text, text + length};
  doc.node() = parser.value();
  return !parser.ok;
}

template <size_t N>
size_t serializeJson(StaticJsonDocument<N> &doc, char *out, size_t size) {
  std::string text = hostjson::dump(*doc.node());
  snprintf(out, size, "%s", text.c_str());
  return strlen(out);
}

template <size_t N>
bool deserializeJson(StaticJsonDocument<N> &doc, const char *data, size_t length) {
  return deserializeJson(doc, reinterpret_cast<const uint8_t *>(data), static_cast<int>(length));
}

template <size_t N>
void serializeJson(StaticJsonDocument<N> &doc, HostSerial &) {
  printf("%s", hostjson::dump(*doc.node()).c_str());
}
