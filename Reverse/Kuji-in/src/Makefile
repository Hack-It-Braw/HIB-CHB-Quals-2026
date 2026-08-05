# Host-side convenience wrapper. All real work happens in the container (see build.sh);
# nothing here installs LLVM on the host.
#
#   make          build the image, run the build, populate ../dist
#   make shell    drop into the build container
#   make clean    remove build artifacts (leaves the image alone)

IMAGE   := kuji-in-build
TOP     := $(CURDIR)/..
DOCKER  ?= docker

.PHONY: all image build dist shell clean distclean

all: dist

image:
	$(DOCKER) build -t $(IMAGE) -f $(CURDIR)/Dockerfile.build $(CURDIR)

build: image
	$(DOCKER) run --rm -v "$(TOP)":/work -w /work $(IMAGE) sh /work/src/build.sh

dist: build
	mkdir -p $(TOP)/dist/samples
	cp $(TOP)/build/kuji-in $(TOP)/dist/kuji-in
	chmod +x $(TOP)/dist/kuji-in
	cp $(TOP)/build/png/*.png $(TOP)/dist/samples/
	@echo "dist populated:"
	@ls -l $(TOP)/dist $(TOP)/dist/samples

shell: image
	$(DOCKER) run --rm -it -v "$(TOP)":/work -w /work $(IMAGE) bash

clean:
	rm -rf $(TOP)/build

distclean: clean
	rm -f $(TOP)/dist/kuji-in
	rm -f $(TOP)/dist/samples/*.png
