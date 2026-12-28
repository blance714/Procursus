ifneq ($(PROCURSUS),1)
$(error Use the main Makefile)
endif

SUBPROJECTS       += fastfetch
FASTFETCH_VERSION := 2.73.1
DEB_FASTFETCH_V   ?= $(FASTFETCH_VERSION)

ifeq ($(PLATFORM),appletvos)
FASTFETCH_DEPLOYMENT_TARGET := $(APPLETVOS_DEPLOYMENT_TARGET)
else ifeq ($(PLATFORM),iphoneos)
FASTFETCH_DEPLOYMENT_TARGET := $(IPHONEOS_DEPLOYMENT_TARGET)
endif

fastfetch-setup: setup
	$(call GITHUB_ARCHIVE,fastfetch-cli,fastfetch,$(FASTFETCH_VERSION),$(FASTFETCH_VERSION))
	$(call EXTRACT_TAR,fastfetch-$(FASTFETCH_VERSION).tar.gz,fastfetch-$(FASTFETCH_VERSION),fastfetch)
	$(call DO_PATCH,fastfetch,fastfetch,-p1)
	mkdir -p $(BUILD_WORK)/fastfetch/build

ifneq ($(wildcard $(BUILD_WORK)/fastfetch/.build_complete),)
fastfetch:
	@echo "Using previously built fastfetch."
else
fastfetch: fastfetch-setup
	cd $(BUILD_WORK)/fastfetch/build && cmake . \
		$(DEFAULT_CMAKE_FLAGS) \
		-DCMAKE_OBJC_FLAGS="$(CFLAGS)" \
		-DCMAKE_EXE_LINKER_FLAGS="$(LDFLAGS)" \
		-DTARGET_DIR_ROOT="$(MEMO_PREFIX)" \
		-DTARGET_DIR_USR="$(MEMO_PREFIX)$(MEMO_SUB_PREFIX)" \
		-DTARGET_DIR_ETC="$(MEMO_PREFIX)/etc" \
		-DFF_IOS_DEPLOYMENT_TARGET="$(FASTFETCH_DEPLOYMENT_TARGET)" \
		-DBUILD_FLASHFETCH=OFF \
		-DBUILD_TESTS=OFF \
		-DENABLE_SYSTEM_YYJSON=OFF \
		-DENABLE_VULKAN=OFF \
		-DENABLE_OPENCL=OFF \
		-DENABLE_OPENGL=OFF \
		-DENABLE_CHAFA=OFF \
		-DENABLE_IMAGEMAGICK6=OFF \
		-DENABLE_IMAGEMAGICK7=OFF \
		-DENABLE_SQLITE3=OFF \
		-DENABLE_RPM=OFF \
		-DENABLE_DBUS=OFF \
		-DENABLE_GIO=OFF \
		-DENABLE_DCONF=OFF \
		-DENABLE_XFCONF=OFF \
		-DENABLE_ELF=OFF \
		..
	+$(MAKE) -C $(BUILD_WORK)/fastfetch/build
	+$(MAKE) -C $(BUILD_WORK)/fastfetch/build install \
		DESTDIR="$(BUILD_STAGE)/fastfetch"
	$(call AFTER_BUILD)
endif

fastfetch-package: fastfetch-stage
	# fastfetch.mk Package Structure
	rm -rf $(BUILD_DIST)/fastfetch

	# fastfetch.mk Prep fastfetch
	cp -a $(BUILD_STAGE)/fastfetch $(BUILD_DIST)

	# fastfetch.mk Sign
	$(call SIGN,fastfetch,general.xml)

	# fastfetch.mk Make .debs
	$(call PACK,fastfetch,DEB_FASTFETCH_V)

	# fastfetch.mk Build cleanup
	rm -rf $(BUILD_DIST)/fastfetch

.PHONY: fastfetch fastfetch-package
