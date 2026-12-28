ifneq ($(PROCURSUS),1)
$(error Use the main Makefile)
endif

SUBPROJECTS     += ripgrep
RIPGREP_VERSION := 14.1.1
DEB_RIPGREP_V   ?= $(RIPGREP_VERSION)

ripgrep-setup: setup
	$(call GITHUB_ARCHIVE,BurntSushi,ripgrep,$(RIPGREP_VERSION),$(RIPGREP_VERSION))
	$(call EXTRACT_TAR,ripgrep-$(RIPGREP_VERSION).tar.gz,ripgrep-$(RIPGREP_VERSION),ripgrep)

ifneq ($(wildcard $(BUILD_WORK)/ripgrep/.build_complete),)
ripgrep:
	@echo "Using previously built ripgrep."
else
ripgrep: ripgrep-setup pcre2
ifneq (,$(filter appletvos% watchos% bridgeos%,$(MEMO_TARGET)))
	cd $(BUILD_WORK)/ripgrep && $(DEFAULT_RUST_FLAGS) cargo +nightly build \
		-Z build-std=std,panic_abort \
		--release \
		--target=$(RUST_TARGET) \
		--features pcre2
else
	cd $(BUILD_WORK)/ripgrep && $(DEFAULT_RUST_FLAGS) cargo build \
		--release \
		--target=$(RUST_TARGET) \
		--features pcre2
endif
	$(INSTALL) -Dm755 $(BUILD_WORK)/ripgrep/target/$(RUST_TARGET)/release/rg $(BUILD_STAGE)/ripgrep/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/bin/rg
	mkdir -p $(BUILD_STAGE)/ripgrep/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/{zsh/site-functions,bash-completion/completions,man/man1}
	cd $(BUILD_WORK)/ripgrep && env -u CFLAGS -u CXXFLAGS -u CPPFLAGS -u LDFLAGS -u SDKROOT -u CC -u CXX cargo build --release --no-default-features
	$(BUILD_WORK)/ripgrep/target/release/rg --generate complete-zsh > $(BUILD_STAGE)/ripgrep/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/zsh/site-functions/_rg
	$(BUILD_WORK)/ripgrep/target/release/rg --generate complete-bash > $(BUILD_STAGE)/ripgrep/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/bash-completion/completions/rg
	$(BUILD_WORK)/ripgrep/target/release/rg --generate man > $(BUILD_STAGE)/ripgrep/$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)/share/man/man1/rg.1
	$(call AFTER_BUILD)
endif

ripgrep-package: ripgrep-stage
	# ripgrep.mk Package Structure
	rm -rf $(BUILD_DIST)/ripgrep

	# ripgrep.mk Prep ripgrep
	cp -a $(BUILD_STAGE)/ripgrep $(BUILD_DIST)

	# ripgrep.mk Sign
	$(call SIGN,ripgrep,general.xml)

	# ripgrep.mk Make .debs
	$(call PACK,ripgrep,DEB_RIPGREP_V)

	# ripgrep.mk Build cleanup
	rm -rf $(BUILD_DIST)/ripgrep

.PHONY: ripgrep ripgrep-package
