CC      ?= gcc
CFLAGS  ?= -O2 -no-pie -fno-stack-protector -s
LDLIBS  ?= -lcurl
DIST     = ../dist
BIN      = $(DIST)/zcomposer
OUT      = $(DIST)/out.txt
FLAG     = flag.txt

.PHONY: all out verify clean distclean

all: verify

$(BIN): zcomposer.c | $(DIST)
	$(CC) $(CFLAGS) -o $@ zcomposer.c $(LDLIBS)
	strip --strip-all $@

$(DIST):
	mkdir -p $(DIST)

# out.txt is produced by a real API call: the shipped binary is handed the flag.
$(OUT): $(BIN) $(FLAG)
	$(BIN) "$$(cat $(FLAG))" > $@

out: $(OUT)

# The reference must agree with what the orchestrator actually returned.
verify: $(OUT)
	python3 ref.py --verify

clean:
	rm -f $(BIN) $(OUT)

distclean: clean
