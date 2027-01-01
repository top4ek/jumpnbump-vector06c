ASSETS = build/graphics-format.inc build/level-tiles.lz build/level-tile-index.bin build/game-palette.bin build/level-art.rle build/level.rle build/level-mono.rle build/rabbit-mask.bin build/rabbit-game-mask.bin build/rabbit-game-mask-index.bin build/level-map.bin build/level-map-padded.bin build/x-scale.bin build/ui-font.bin build/ui-font-index.bin build/ui-hud-font.bin build/ui-hud-font-index.bin
SOURCES = src/game.asm src/math.asm src/physics.asm src/keyboard.asm src/keymaps.asm src/interactions.asm src/ui.asm src/results.asm src/sound.asm src/composite.asm src/background.asm src/animation.asm
GAME_OUTPUTS = build/jumpnbump.rom build/jumpnbump.lst build/jumpnbump.elf

.PHONY: all check check-startup check-input check-scene check-motion check-jump check-players check-render-edges check-reference check-interactions check-layouts check-ui check-animation profile-cost profile-budget capture run
.PHONY: check-tiles
all: $(GAME_OUTPUTS)
	@size=$$(wc -c < "$<") || exit 1; \
	limit=$$((0x6D00 - 0x0100)); \
	if [ "$$size" -eq 0 ] || [ "$$size" -gt "$$limit" ]; then \
		echo "$<: $$size bytes; expected 1..$$limit bytes below 6D00h" >&2; \
		exit 1; \
	fi; \
	echo "$<: $$size bytes, $$((limit - size)) bytes free below 6D00h"

$(ASSETS) &: tools/assets.py tools/color_assets.py vendor/jnb-src.zip
	python3 tools/assets.py

$(GAME_OUTPUTS) &: $(SOURCES) $(ASSETS)
	mkdir -p build
	v6asm src/game.asm -c i8080 -o build/jumpnbump.rom -l -g

build/input-probe.rom: src/input-probe.asm src/keyboard.asm
	mkdir -p build
	v6asm src/input-probe.asm -c i8080 -o $@ -l -g

build/arena-probe.rom: src/arena-probe.asm $(ASSETS)
	mkdir -p build
	v6asm src/arena-probe.asm -c i8080 -o $@ -l -g

check: check-startup check-input check-scene check-motion check-jump check-players check-render-edges check-reference check-interactions check-layouts check-ui check-animation
check: check-tiles

check-tiles: build/level-tiles.lz build/level-tile-index.bin
	python3 tools/check_tiles.py

check-startup:
	python3 tools/verify.py

check-input: build/input-probe.rom
	python3 tools/verify_input.py

check-scene: build/arena-probe.rom
	python3 tools/verify_scene.py

check-motion: build/jumpnbump.rom
	python3 tools/verify_motion.py

check-jump: build/jumpnbump.rom
	python3 tools/verify_jump.py

check-players: build/jumpnbump.rom
	python3 tools/verify_players.py

# Headless run; visual frame capture is available through the IPC client.
run: all
	v6emul -rom build/jumpnbump.rom -load-addr 256 -speed 100% -run-frames 120 --dump-cpu

check-reference: build/jumpnbump.rom
	python3 tools/verify_reference.py

check-interactions: build/jumpnbump.rom
	python3 tools/verify_interactions.py

check-layouts: build/jumpnbump.rom
	python3 tools/verify_layouts.py

check-render-edges: build/jumpnbump.rom
	python3 tools/verify_render_edges.py

check-ui: build/jumpnbump.rom
	python3 tools/verify_ui.py
	python3 tools/verify_results.py

check-animation: build/jumpnbump.rom
	python3 tools/verify_animation.py

profile-cost: build/jumpnbump.rom
	python3 tools/profile_cost.py

profile-budget: build/jumpnbump.rom
	python3 tools/profile_budget.py

capture: build/jumpnbump.rom
	python3 tools/capture.py

# Standalone feasibility probe; does not replace the playable ROM.
probe-fullcolor: build/jumpnbump.rom
	python3 tools/fullcolor_probe.py
