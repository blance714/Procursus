ifneq ($(PROCURSUS),1)
$(error Use the main Makefile)
endif

SUBPROJECTS        += nodejs
NODEJS_VERSION     ?= 22.24.0
NODEJS_ABI         ?= 127
DEB_NODEJS_V       ?= $(NODEJS_VERSION)

ifeq ($(UNAME),Linux)
NODEJS_HOST := linux
else ifeq ($(UNAME),Darwin)
NODEJS_HOST := mac
endif

ifeq ($(PLATFORM),iphoneos)
NODEJS_TARGET := mac
NODEJS_PROCURSUS_IOS := 1
else ifeq ($(PLATFORM),appletvos)
NODEJS_TARGET := mac
NODEJS_PROCURSUS_IOS := 1
else ifeq ($(PLATFORM),macosx)
NODEJS_TARGET := mac
NODEJS_PROCURSUS_IOS := 0
endif

NODEJS_HOST_ICU_PREFIX := $(shell brew --prefix icu4c 2>/dev/null || ls -d /opt/homebrew/opt/icu4c* 2>/dev/null | tail -n1)
NODEJS_HOST_CFLAGS     := $(CFLAGS_FOR_BUILD) -g0
NODEJS_HOST_CXXFLAGS   := $(CXXFLAGS_FOR_BUILD) -g0
NODEJS_HOST_CPPFLAGS   := $(CPPFLAGS_FOR_BUILD) $(if $(NODEJS_HOST_ICU_PREFIX),-I$(NODEJS_HOST_ICU_PREFIX)/include)
NODEJS_HOST_LDFLAGS    := $(LDFLAGS_FOR_BUILD) $(if $(NODEJS_HOST_ICU_PREFIX),-L$(NODEJS_HOST_ICU_PREFIX)/lib -Wl$(comma)-rpath$(comma)$(NODEJS_HOST_ICU_PREFIX)/lib)

NODEJS_TARGET_CFLAGS   := $(filter-out -flto=thin,$(CFLAGS)) -g0
NODEJS_TARGET_CXXFLAGS := $(filter-out -flto=thin,$(CXXFLAGS)) -g0
NODEJS_TARGET_LDFLAGS  := $(filter-out -flto=thin,$(LDFLAGS))

NODEJS_COMMON_FLAGS := \
	--prefix=$(MEMO_PREFIX)$(MEMO_SUB_PREFIX) \
	--dest-os=$(NODEJS_TARGET) \
	--dest-cpu=$(MEMO_ARCH) \
	--cross-compiling \
	--shared \
	--shared-zlib \
	--shared-libuv \
	--shared-brotli \
	--shared-nghttp2 \
	--shared-cares \
	--shared-openssl \
	--openssl-use-def-ca-store \
	--openssl-system-ca-path=$(MEMO_PREFIX)/etc/ssl/cert.pem \
	--with-intl=system-icu

nodejs-setup: setup
	$(call DOWNLOAD_FILES,$(BUILD_SOURCE),https://nodejs.org/dist/v$(NODEJS_VERSION)/node-v$(NODEJS_VERSION).tar.xz)
	$(call EXTRACT_TAR,node-v$(NODEJS_VERSION).tar.xz,node-v$(NODEJS_VERSION),nodejs)
	if [ ! -f $(BUILD_WORK)/nodejs/.tvos-patched.done ]; then \
		python3 $(BUILD_MISC)/nodejs/patch_tvos.py $(BUILD_WORK)/nodejs "$(MEMO_PREFIX)" && \
		touch $(BUILD_WORK)/nodejs/.tvos-patched.done; \
	fi

ifeq (,$(NODEJS_HOST))
nodejs:
	@echo "nodejs building not supported on this host os."
else ifeq (,$(NODEJS_TARGET))
nodejs:
	@echo "nodejs building not supported on this target os."
else ifneq ($(wildcard $(BUILD_WORK)/nodejs/.build_complete),)
nodejs:
	@echo "Using previously built nodejs."
else
NODEJS_MAKE_FLAGS := \
	CC_host="$(shell xcrun --sdk macosx --find clang)" \
	CXX_host="$(shell xcrun --sdk macosx --find clang++)" \
	LINK_host="$(shell xcrun --sdk macosx --find clang++)" \
	AR_host="$(shell xcrun --sdk macosx --find ar)" \
	CFLAGS_host="$(NODEJS_HOST_CFLAGS)" \
	CXXFLAGS_host="$(NODEJS_HOST_CXXFLAGS)" \
	CPPFLAGS_host="$(NODEJS_HOST_CPPFLAGS)" \
	LDFLAGS_host="$(NODEJS_HOST_LDFLAGS)" \
	CC="$(CC)" \
	CXX="$(CXX)" \
	LINK="$(CXX)" \
	AR="$(AR)" \
	CFLAGS="$(NODEJS_TARGET_CFLAGS)" \
	CXXFLAGS="$(NODEJS_TARGET_CXXFLAGS)" \
	LDFLAGS="$(NODEJS_TARGET_LDFLAGS)" \
	GYP_DEFINES="target_arch=$(MEMO_ARCH) host_os=$(NODEJS_HOST) target_os=$(NODEJS_TARGET) procursus_target_ios=$(NODEJS_PROCURSUS_IOS)"

nodejs: nodejs-setup nghttp2 openssl brotli libc-ares libuv1 icu4c sqlite3 zstd
	if [ ! -f $(BUILD_WORK)/nodejs/config.gypi ]; then \
		cd $(BUILD_WORK)/nodejs && \
		EXTRA_NODE_FLAGS=""; \
		./configure --help | grep -q -- '--shared-sqlite' && EXTRA_NODE_FLAGS="$$EXTRA_NODE_FLAGS --shared-sqlite"; \
		./configure --help | grep -q -- '--shared-zstd' && EXTRA_NODE_FLAGS="$$EXTRA_NODE_FLAGS --shared-zstd"; \
		$(NODEJS_MAKE_FLAGS) \
		PKG_CONFIG_PATH="$(BUILD_BASE)$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/pkgconfig" \
		./configure \
			$(NODEJS_COMMON_FLAGS) $$EXTRA_NODE_FLAGS && \
		python3 -c 'import json, pathlib, sys; p = pathlib.Path("config.gypi"); build_base = sys.argv[1].rstrip("/"); text = p.read_text(encoding="utf-8"); text = text.replace(build_base, "") if build_base else text; p.write_text(text, encoding="utf-8"); body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#")); js2c = body.replace("\x27", "\"") if "\x27" in body else body; json.loads(js2c); assert "/Users/" not in body, "host /Users/ path leaked into config.gypi"' "$(BUILD_BASE)" && \
		touch out/Makefile; \
	fi

	+$(MAKE) -C $(BUILD_WORK)/nodejs $(NODEJS_MAKE_FLAGS)
	+$(MAKE) -C $(BUILD_WORK)/nodejs install \
		$(NODEJS_MAKE_FLAGS) \
		DESTDIR=$(BUILD_STAGE)/nodejs

	$(LN_S) libnode.$(NODEJS_ABI).dylib $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/libnode.dylib

	if [ -n "$(MEMO_PREFIX)" ]; then \
		for f in \
			$(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/node_modules/npm/bin/npm-cli.js \
			$(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/node_modules/npm/bin/npx-cli.js \
			$(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/node_modules/corepack/dist/corepack.js; do \
			if [ -f "$$f" ]; then \
				sed -i '1s|^#!/usr/bin/env node|#!$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/bin/env node|' "$$f"; \
			fi; \
		done; \
	fi
	$(call AFTER_BUILD,copy)
endif

nodejs-package: nodejs-stage
	# nodejs.mk Package Structure
	rm -rf \
		$(BUILD_DIST)/libnode{$(NODEJS_ABI),-dev} \
		$(BUILD_DIST)/nodejs
	mkdir -p \
		$(BUILD_DIST)/libnode-dev/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib \
		$(BUILD_DIST)/libnode$(NODEJS_ABI)/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib \
		$(BUILD_DIST)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib \
		$(BUILD_DIST)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/doc/nodejs

	# nodejs.mk Prep libnode-dev
	cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/include $(BUILD_DIST)/libnode-dev/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)
	cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/libnode.dylib $(BUILD_DIST)/libnode-dev/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib

	# nodejs.mk Prep libnode$(NODEJS_ABI)
	cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/libnode.$(NODEJS_ABI).dylib $(BUILD_DIST)/libnode$(NODEJS_ABI)/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib
	if [ -d $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/systemtap ]; then \
		mkdir -p $(BUILD_DIST)/libnode$(NODEJS_ABI)/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share; \
		cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/systemtap $(BUILD_DIST)/libnode$(NODEJS_ABI)/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share; \
	fi

	# nodejs.mk Prep nodejs (includes npm, npx, corepack)
	cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/bin $(BUILD_DIST)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)
	cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib/node_modules $(BUILD_DIST)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib
	if [ -d $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/doc/node ]; then \
		cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/doc/node/* $(BUILD_DIST)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/doc/nodejs; \
	fi
	cp -a $(BUILD_STAGE)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/man $(BUILD_DIST)/nodejs/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share

	# nodejs.mk Sign
	$(call SIGN,libnode$(NODEJS_ABI),general.xml)
	$(call SIGN,nodejs,nodejs.xml)

	# nodejs.mk Make .debs
	$(call PACK,libnode-dev,DEB_NODEJS_V)
	$(call PACK,libnode$(NODEJS_ABI),DEB_NODEJS_V)
	$(call PACK,nodejs,DEB_NODEJS_V)

	# nodejs.mk Build cleanup
	rm -rf \
		$(BUILD_DIST)/libnode{$(NODEJS_ABI),-dev} \
		$(BUILD_DIST)/nodejs

.PHONY: nodejs nodejs-package
