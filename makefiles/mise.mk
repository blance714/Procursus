ifneq ($(PROCURSUS),1)
$(error Use the main Makefile)
endif

SUBPROJECTS  += mise
MISE_VERSION := 2026.2.10
DEB_MISE_V   ?= $(MISE_VERSION)-1

mise-setup: setup
	$(call GITHUB_ARCHIVE,jdx,mise,$(MISE_VERSION),v$(MISE_VERSION))
	$(call EXTRACT_TAR,mise-$(MISE_VERSION).tar.gz,mise-$(MISE_VERSION),mise)
	$(call DO_PATCH,mise,mise,-p1)

ifneq ($(wildcard $(BUILD_WORK)/mise/.build_complete),)
mise:
	@echo "Using previously built mise."
else
mise: mise-setup
ifneq (,$(filter appletvos% watchos% bridgeos%,$(MEMO_TARGET)))
	if [ ! -f $(BUILD_WORK)/mise/.tvos-vendor/.prepared ]; then \
		cd $(BUILD_WORK)/mise && \
		cargo +nightly fetch && \
		/usr/bin/python3 $(BUILD_MISC)/mise/prepare-tvos-vendor.py && \
		touch $(BUILD_WORK)/mise/.tvos-vendor/.prepared; \
	fi
	cd $(BUILD_WORK)/mise && env -u CFLAGS -u CXXFLAGS -u CPPFLAGS -u LDFLAGS -u CC -u CXX -u SDKROOT \
		$(MEMO_DEPLOYMENT) \
		$(DEFAULT_RUST_DEPLOYMENT) \
		PKG_CONFIG="$(RUST_TARGET)-pkg-config" \
		PKG_CONFIG_ALLOW_CROSS=1 \
		RUSTFLAGS="-L $(BUILD_BASE)/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/lib $(DEFAULT_RUST_EXTRA_FLAGS) -Clink-arg=-isysroot -Clink-arg=$(TARGET_SYSROOT)" \
		CARGO_PROFILE_RELEASE_LTO=fat \
		CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1 \
		CARGO_PROFILE_RELEASE_STRIP=symbols \
		CARGO_PROFILE_RELEASE_OPT_LEVEL=z \
		CARGO_PROFILE_RELEASE_PANIC=abort \
		cargo +nightly rustc \
		-Z build-std=std,panic_abort \
		--release \
		--target=$(RUST_TARGET) \
		--no-default-features \
		--features "rustls,vfox/vendored-lua" \
		--bin mise -- -Clink-arg=-Wl,-exported_symbol,_main
else
	cd $(BUILD_WORK)/mise && $(DEFAULT_RUST_FLAGS) \
		CARGO_PROFILE_RELEASE_LTO=thin \
		CARGO_PROFILE_RELEASE_STRIP=symbols \
		cargo build \
		--release \
		--target=$(RUST_TARGET) \
		--no-default-features \
		--features "rustls,vfox/vendored-lua"
endif
	$(INSTALL) -Dm755 $(BUILD_WORK)/mise/target/$(RUST_TARGET)/release/mise $(BUILD_STAGE)/mise/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/bin/mise
	$(INSTALL) -Dm644 $(BUILD_WORK)/mise/completions/_mise $(BUILD_STAGE)/mise/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/zsh/site-functions/_mise
	$(INSTALL) -Dm644 $(BUILD_WORK)/mise/completions/mise.bash $(BUILD_STAGE)/mise/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/bash-completion/completions/mise
	$(INSTALL) -Dm644 $(BUILD_WORK)/mise/completions/mise.fish $(BUILD_STAGE)/mise/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/fish/vendor_completions.d/mise.fish
	$(INSTALL) -Dm644 $(BUILD_WORK)/mise/man/man1/mise.1 $(BUILD_STAGE)/mise/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/man/man1/mise.1
	$(call AFTER_BUILD)
endif

mise-package: mise-stage
	# mise.mk Package Structure
	rm -rf $(BUILD_DIST)/mise

	# mise.mk Prep mise
	cp -a $(BUILD_STAGE)/mise $(BUILD_DIST)

	# mise.mk Sign
	$(call SIGN,mise,general.xml)

	# mise.mk Make .debs
	$(call PACK,mise,DEB_MISE_V)

	# mise.mk Build cleanup
	rm -rf $(BUILD_DIST)/mise

.PHONY: mise mise-package
