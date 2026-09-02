# Dual planar-3R chess robot
#
#   make install          create venv (if needed) and install requirements.txt
#   make run              launch the visual twin (random moves, no Stockfish)
#   make test             run unit tests
#   make firmware-sync    copy firmware/robot_ids.h into both sketch folders
#   make record-gif       write Images/simulator.gif
#
# Make cannot leave a venv "activated" in your interactive shell. These targets
# call venv's python/pip directly, which is the reliable equivalent.
#
# Works with GnuWin32 make on Windows and GNU make on Unix.

.PHONY: install run test firmware-sync record-gif help

ifeq ($(OS),Windows_NT)
    VENV_DIR   := venv
    VENV_PY    := $(VENV_DIR)/Scripts/python.exe
    PYTHON_SYS := python
else
    VENV_DIR   := venv
    VENV_PY    := $(VENV_DIR)/bin/python
    PYTHON_SYS := python3
endif

help:
	@echo Targets:
	@echo   make install         - create ./venv if missing, then pip install -r requirements.txt
	@echo   make run             - ensure install, then launch the visual twin (random moves)
	@echo   make test            - run unit tests with the venv interpreter
	@echo   make firmware-sync   - copy firmware/robot_ids.h into both sketch folders
	@echo   make record-gif      - write Images/simulator.gif from the headless twin

# Create the virtual environment when the interpreter is missing.
$(VENV_PY):
	@echo Creating virtual environment in ./$(VENV_DIR) ...
	$(PYTHON_SYS) -m venv $(VENV_DIR)
	@echo Virtual environment ready.

# Install / refresh dependencies into the venv.
install: $(VENV_PY)
	@echo Installing dependencies from requirements.txt ...
	"$(VENV_PY)" -m pip install --upgrade pip
	"$(VENV_PY)" -m pip install -r requirements.txt
	@echo Install complete.
	@echo To activate in PowerShell: .\venv\Scripts\Activate.ps1
	@echo To activate in cmd.exe:    venv\Scripts\activate.bat
	@echo To activate in bash:       source venv/bin/activate

# Launch the visual twin with random legal moves (no Stockfish required).
run: install
	@echo Launching visual simulator ...
	"$(VENV_PY)" -m chess_robot visual --random --seed 1

record-gif: install
	"$(VENV_PY)" -m pip install pillow
	"$(VENV_PY)" -m chess_robot visual --record Images/simulator.gif --random --seed 1 --speed 6 --max-plies 8 --seconds 12 --width 960 --height 600

test: install
	"$(VENV_PY)" -m unittest discover -v

firmware-sync:
	@echo Syncing firmware/robot_ids.h into both sketches ...
	$(PYTHON_SYS) -c "import shutil; shutil.copyfile('firmware/robot_ids.h', 'firmware/esp32_gateway/robot_ids.h'); shutil.copyfile('firmware/robot_ids.h', 'firmware/esp32_arm_receiver/robot_ids.h')"
