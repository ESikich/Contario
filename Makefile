PYTHON := python3
VENV_PYTHON := .venv/bin/python
CONTRA := roms/Contra.nes
SMB := roms/Super Mario Bros.nes

.PHONY: verify extract setup setup-smb decode-map build playtest terrain-playtest package-playtest package-terrain test clean

verify:
	$(PYTHON) -m tools.contario verify --contra "$(CONTRA)" --smb "$(SMB)"

extract: verify
	$(PYTHON) -m tools.contario extract --smb "$(SMB)" --output generated

setup:
	$(PYTHON) -m tools.contario setup-contra --cache .cache/nes-contra-us

.venv/bin/python: requirements.txt
	$(PYTHON) -m venv .venv
	$(VENV_PYTHON) -m pip install -r requirements.txt

setup-smb: .venv/bin/python
	$(VENV_PYTHON) -m tools.contario setup-smb --smb "$(SMB)" --cache .cache

decode-map: verify extract setup-smb
	$(VENV_PYTHON) -m tools.contario decode-map --smb "$(SMB)" --cache .cache --output generated

build: verify extract setup
	$(PYTHON) -m tools.contario build-baseline --contra "$(CONTRA)" --cache .cache/nes-contra-us --output build/contario.nes

playtest: verify setup
	$(PYTHON) -m tools.contario build-playtest --contra "$(CONTRA)" --cache .cache/nes-contra-us --output build/contario-playtest.nes

terrain-playtest: verify setup-smb
	$(VENV_PYTHON) -m tools.contario build-terrain-playtest --contra "$(CONTRA)" --smb "$(SMB)" --cache .cache --output build/contario-terrain.nes

package-terrain: terrain-playtest
	$(VENV_PYTHON) -m tools.contario package-playtest --rom build/contario-terrain.nes --output dist/contario-terrain-windows.zip

package-playtest: playtest
	$(PYTHON) -m tools.contario package-playtest --rom build/contario-playtest.nes --output dist/contario-playtest-windows.zip

test: .venv/bin/python
	$(VENV_PYTHON) -m unittest discover -s tests -v

clean:
	rm -rf build generated dist
