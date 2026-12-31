SOURCES := $(shell find sources -type f | sed 's/ /\\ /g')
VARIABLE_FONTS = $(shell find fonts/variable -type f -name "*.ttf")

help:
	@echo "###"
	@echo "# Build targets for Norsveiga"
	@echo "###"
	@echo
	@echo "  make build:  builds the fonts into fonts/"
	@echo "  make test:   checks the fonts with Fontspector (Google Fonts profile)"
	@echo "  make proof:  writes HTML proofs into out/proof/"
	@echo

build: build.stamp

venv: venv/touchfile

build.stamp: venv/touchfile $(SOURCES)
	rm -rf fonts
	. venv/bin/activate; export SOURCE_DATE_EPOCH=1791453915; \
		gftools builder sources/config.yaml && \
		python scripts/add_static_stat.py fonts/ttf/*.ttf fonts/otf/*.otf fonts/webfonts/*.woff2 && \
		python scripts/prune_statics.py fonts/ttf/*.ttf fonts/otf/*.otf fonts/webfonts/*.woff2 && \
		python scripts/tidy_statics.py fonts/ttf/*.ttf fonts/otf/*.otf fonts/webfonts/*.woff2 && \
		python scripts/set_flags.py fonts/variable/*.ttf fonts/ttf/*.ttf fonts/otf/*.otf fonts/webfonts/*.woff2 && \
		python scripts/version_string.py fonts/ttf/*.ttf fonts/webfonts/*.woff2 && \
		touch build.stamp

venv/touchfile: requirements.txt
	test -d venv || python3 -m venv venv
	. venv/bin/activate; pip install -Ur requirements.txt
	touch venv/touchfile

test: build.stamp
	which fontspector || (echo "fontspector not found. Please install it with 'cargo binstall fontspector'." && exit 1)
	mkdir -p out/fontspector
	fontspector --profile googlefonts -l warn --full-lists --succinct \
		--html out/fontspector/fontspector-report.html \
		--ghmarkdown out/fontspector/fontspector-report.md $(VARIABLE_FONTS)

proof: build.stamp
	which diff3proof || (echo "diff3proof not found. Please install it with 'cargo binstall diffenator3'." && exit 1)
	mkdir -p out/proof
	diff3proof $(VARIABLE_FONTS) --output out/proof

clean:
	rm -rf venv build.stamp out

.PHONY: help build venv test proof clean
