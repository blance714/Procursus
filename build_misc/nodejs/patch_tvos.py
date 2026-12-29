#!/usr/bin/env python3
"""
Version-agnostic tvOS / iOS arm64 cross-compilation patcher for Node.js
(supports Node 20.x, 22.x, 24.x, and future point/major releases).

Applies every fix previously encoded in 0001-tvos-arm64-cross-build.patch using
semantic pattern matching with strict assertions so any upstream drift fails
fast instead of silently producing a broken build.
"""

from __future__ import annotations

import pathlib
import re
import sys


def replace_exact(path: pathlib.Path, old: str, new: str, *, label: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    found = text.count(old)
    if found != count:
        raise RuntimeError(
            f"[patch_tvos] {path.name} ({label}): expected {count} occurrence(s), found {found}"
        )
    path.write_text(text.replace(old, new, count), encoding="utf-8")


def replace_regex(path: pathlib.Path, pattern: str, repl: str, *, label: str, count: int = 1, flags: int = 0) -> None:
    text = path.read_text(encoding="utf-8")
    new_text, n = re.subn(pattern, repl, text, count=count, flags=flags)
    if n != count:
        raise RuntimeError(
            f"[patch_tvos] {path.name} ({label}): regex expected {count} match(es), matched {n}"
        )
    path.write_text(new_text, encoding="utf-8")


def patch_configure_py(root: pathlib.Path) -> None:
    p = root / "configure.py"
    text = p.read_text(encoding="utf-8")
    if (
        "target_only = bool(options.cross_compiling" in text
        and "icu_target = {'include_dirs'" in text
        and "output['variables'] = {'procursus_target_toolset': 'target'}" in text
    ):
        return

    # Node 24+: def configure_library(lib, output, pkgname=None, libraries_key='libraries'):
    old_v24 = """def configure_library(lib, output, pkgname=None, libraries_key='libraries'):
  shared_lib = 'shared_' + lib
  output['variables']['node_' + shared_lib] = b(getattr(options, shared_lib))
  libraries = output[libraries_key] if libraries_key in output else output['variables'][libraries_key]

  if getattr(options, shared_lib):
    (pkg_libs, pkg_cflags, pkg_libpath, _) = pkg_config(pkgname or lib)

    if options.__dict__[shared_lib + '_includes']:
      output['include_dirs'] += [options.__dict__[shared_lib + '_includes']]
    elif pkg_cflags:
      stripped_flags = [flag.strip() for flag in pkg_cflags.split('-I')]
      output['include_dirs'] += [flag for flag in stripped_flags if flag]

    # libpath needs to be provided ahead libraries
    if options.__dict__[shared_lib + '_libpath']:
      if flavor == 'win':
        if 'msvs_settings' not in output:
          output['msvs_settings'] = { 'VCLinkerTool': { 'AdditionalOptions': [] } }
        output['msvs_settings']['VCLinkerTool']['AdditionalOptions'] += [
          f"/LIBPATH:{options.__dict__[shared_lib + '_libpath']}"]
      else:
        libraries += [
            f"-L{options.__dict__[shared_lib + '_libpath']}"]
    elif pkg_libpath:
      libraries += [pkg_libpath]

    default_libs = getattr(options, shared_lib + '_libname')

    if default_libs:
      libraries += [f'-l{l}' for l in default_libs.split(',')]
    elif pkg_libs:
      libraries += pkg_libs.split()"""

    new_v24 = """def configure_library(lib, output, pkgname=None, libraries_key='libraries'):
  shared_lib = 'shared_' + lib
  output['variables']['node_' + shared_lib] = b(getattr(options, shared_lib))
  libraries = output[libraries_key] if libraries_key in output else output['variables'][libraries_key]

  if getattr(options, shared_lib):
    (pkg_libs, pkg_cflags, pkg_libpath, _) = pkg_config(pkgname or lib)
    target_only = bool(options.cross_compiling and lib != 'zlib' and libraries_key == 'libraries')
    if target_only:
      dest = {'include_dirs': [], 'libraries': []}
      dest_libs = dest['libraries']
    else:
      dest = output
      dest_libs = libraries

    if options.__dict__[shared_lib + '_includes']:
      dest['include_dirs'] += [options.__dict__[shared_lib + '_includes']]
    elif pkg_cflags:
      stripped_flags = [flag.strip() for flag in pkg_cflags.split('-I')]
      dest['include_dirs'] += [flag for flag in stripped_flags if flag]

    # libpath needs to be provided ahead libraries
    if options.__dict__[shared_lib + '_libpath']:
      if flavor == 'win':
        if 'msvs_settings' not in dest:
          dest['msvs_settings'] = { 'VCLinkerTool': { 'AdditionalOptions': [] } }
        dest['msvs_settings']['VCLinkerTool']['AdditionalOptions'] += [
          f"/LIBPATH:{options.__dict__[shared_lib + '_libpath']}"]
      else:
        dest_libs += [
            f"-L{options.__dict__[shared_lib + '_libpath']}"]
    elif pkg_libpath:
      dest_libs += [pkg_libpath]

    default_libs = getattr(options, shared_lib + '_libname')

    if default_libs:
      dest_libs += [f'-l{l}' for l in default_libs.split(',')]
    elif pkg_libs:
      dest_libs += pkg_libs.split()

    if target_only:
      output.setdefault('target_conditions', []).append(
          ['_toolset==procursus_target_toolset', dest])"""

    # Node 20 / 22: def configure_library(lib, output, pkgname=None):
    old_v20_22 = """def configure_library(lib, output, pkgname=None):
  shared_lib = 'shared_' + lib
  output['variables']['node_' + shared_lib] = b(getattr(options, shared_lib))

  if getattr(options, shared_lib):
    (pkg_libs, pkg_cflags, pkg_libpath, _) = pkg_config(pkgname or lib)

    if options.__dict__[shared_lib + '_includes']:
      output['include_dirs'] += [options.__dict__[shared_lib + '_includes']]
    elif pkg_cflags:
      stripped_flags = [flag.strip() for flag in pkg_cflags.split('-I')]
      output['include_dirs'] += [flag for flag in stripped_flags if flag]

    # libpath needs to be provided ahead libraries
    if options.__dict__[shared_lib + '_libpath']:
      if flavor == 'win':
        if 'msvs_settings' not in output:
          output['msvs_settings'] = { 'VCLinkerTool': { 'AdditionalOptions': [] } }
        output['msvs_settings']['VCLinkerTool']['AdditionalOptions'] += [
          f"/LIBPATH:{options.__dict__[shared_lib + '_libpath']}"]
      else:
        output['libraries'] += [
            f"-L{options.__dict__[shared_lib + '_libpath']}"]
    elif pkg_libpath:
      output['libraries'] += [pkg_libpath]

    default_libs = getattr(options, shared_lib + '_libname')
    default_libs = [f'-l{l}' for l in default_libs.split(',')]

    if default_libs:
      output['libraries'] += default_libs
    elif pkg_libs:
      output['libraries'] += pkg_libs.split()"""

    new_v20_22 = """def configure_library(lib, output, pkgname=None):
  shared_lib = 'shared_' + lib
  output['variables']['node_' + shared_lib] = b(getattr(options, shared_lib))

  if getattr(options, shared_lib):
    (pkg_libs, pkg_cflags, pkg_libpath, _) = pkg_config(pkgname or lib)
    target_only = bool(options.cross_compiling and lib != 'zlib')
    if target_only:
      dest = {'include_dirs': [], 'libraries': []}
    else:
      dest = output

    if options.__dict__[shared_lib + '_includes']:
      dest['include_dirs'] += [options.__dict__[shared_lib + '_includes']]
    elif pkg_cflags:
      stripped_flags = [flag.strip() for flag in pkg_cflags.split('-I')]
      dest['include_dirs'] += [flag for flag in stripped_flags if flag]

    # libpath needs to be provided ahead libraries
    if options.__dict__[shared_lib + '_libpath']:
      if flavor == 'win':
        if 'msvs_settings' not in dest:
          dest['msvs_settings'] = { 'VCLinkerTool': { 'AdditionalOptions': [] } }
        dest['msvs_settings']['VCLinkerTool']['AdditionalOptions'] += [
          f"/LIBPATH:{options.__dict__[shared_lib + '_libpath']}"]
      else:
        dest['libraries'] += [
            f"-L{options.__dict__[shared_lib + '_libpath']}"]
    elif pkg_libpath:
      dest['libraries'] += [pkg_libpath]

    default_libs = getattr(options, shared_lib + '_libname')
    default_libs = [f'-l{l}' for l in default_libs.split(',')]

    if default_libs:
      dest['libraries'] += default_libs
    elif pkg_libs:
      dest['libraries'] += pkg_libs.split()

    if target_only:
      output.setdefault('target_conditions', []).append(
          ['_toolset==procursus_target_toolset', dest])"""

    if "target_only = bool(options.cross_compiling" not in text:
        if old_v24 in text:
            text = text.replace(old_v24, new_v24, 1)
        elif old_v20_22 in text:
            text = text.replace(old_v20_22, new_v20_22, 1)
        else:
            raise RuntimeError("[patch_tvos] configure.py: unrecognized configure_library() structure")

    # Also isolate system-icu target include_dirs & libpath to _toolset=="target" when
    # cross-compiling so host tools (simdutf#host, mksnapshot#host, etc.) never pick up
    # target build_base headers/libs and instead resolve ICU via CPPFLAGS_host/LDFLAGS_host.
    old_icu = """    # libpath provides linker path which may contain spaces
    if libpath:
      o['libraries'] += [libpath]
    # safe to split, cannot contain spaces
    o['libraries'] += libs.split()
    if cflags:
      stripped_flags = [flag.strip() for flag in cflags.split('-I')]
      o['include_dirs'] += [flag for flag in stripped_flags if flag]"""

    new_icu = """    if options.cross_compiling:
      icu_target = {'include_dirs': [], 'libraries': []}
      if libpath:
        icu_target['libraries'] += [libpath]
      if cflags:
        stripped_flags = [flag.strip() for flag in cflags.split('-I')]
        icu_target['include_dirs'] += [flag for flag in stripped_flags if flag]
      o.setdefault('target_conditions', []).append(
          ['_toolset==procursus_target_toolset', icu_target])
      # Both host and target need -licui18n -licuuc (host resolves via LDFLAGS_host)
      o['libraries'] += libs.split()
    else:
      # libpath provides linker path which may contain spaces
      if libpath:
        o['libraries'] += [libpath]
      # safe to split, cannot contain spaces
      o['libraries'] += libs.split()
      if cflags:
        stripped_flags = [flag.strip() for flag in cflags.split('-I')]
        o['include_dirs'] += [flag for flag in stripped_flags if flag]"""

    if "icu_target = {'include_dirs'" not in text:
        if old_icu not in text:
            raise RuntimeError("[patch_tvos] configure.py: unrecognized system-icu block")
        text = text.replace(old_icu, new_icu, 1)

    old_td_vars = "variables = output['variables']\ndel output['variables']\n"
    new_td_vars = (
        "variables = output['variables']\n"
        "del output['variables']\n"
        "if options.cross_compiling:\n"
        "  output['variables'] = {'procursus_target_toolset': 'target'}\n"
    )
    if "output['variables'] = {'procursus_target_toolset': 'target'}" not in text:
        if old_td_vars not in text:
            raise RuntimeError("[patch_tvos] configure.py: unrecognized target_defaults variables move")
        text = text.replace(old_td_vars, new_td_vars, 1)

    p.write_text(text, encoding="utf-8")


def patch_node_gyp(root: pathlib.Path) -> None:
    replace_exact(
        root / "node.gyp",
        """        [ 'node_shared_libuv=="false"', {
          'dependencies': [ 'deps/uv/uv.gyp:libuv#host' ],
        }],""",
        """        [ 'node_shared_libuv=="false" or want_separate_host_toolset==1', {
          'dependencies': [ 'deps/uv/uv.gyp:libuv#host' ],
        }],""",
        label="libuv#host for cross-compiling",
    )


def patch_node_gypi(root: pathlib.Path) -> None:
    p = root / "node.gypi"
    text = p.read_text(encoding="utf-8")
    if "procursus_target_ios==1" in text:
        return
    if "'-framework CoreFoundation -framework Security'" not in text:
        # Node 20 only links CoreFoundation (no Security framework)
        return
    replace_exact(
        p,
        """      'libraries': [ '-framework CoreFoundation -framework Security' ],
      'defines!': [
        'NODE_PLATFORM="mac"',
      ],
      'defines': [
        # we need to use node's preferred "darwin" rather than gyp's preferred "mac"
        'NODE_PLATFORM="darwin"',
      ],""",
        """      'defines!': [
        'NODE_PLATFORM="mac"',
      ],
      'defines': [
        # we need to use node's preferred "darwin" rather than gyp's preferred "mac"
        'NODE_PLATFORM="darwin"',
      ],
      'conditions': [
        [ 'procursus_target_ios==1', {
          'libraries': [ '-framework CoreFoundation' ],
        }, {
          'libraries': [ '-framework CoreFoundation -framework Security' ],
        }],
      ],""",
        label="omit Security framework on iOS/tvOS",
    )


def patch_common_gypi(root: pathlib.Path) -> None:
    p = root / "common.gypi"
    text = p.read_text(encoding="utf-8")
    if "'procursus_target_ios%': 0," not in text:
        replace_exact(
            p,
            "    'ubsan%': 0,\n",
            "    'ubsan%': 0,\n    'procursus_target_ios%': 0,\n",
            label="declare procursus_target_ios variable",
        )
        text = p.read_text(encoding="utf-8")

    if "['procursus_target_ios==0 or _toolset==\"host\"'" not in text:
        m = re.search(r"([ \t]*)'MACOSX_DEPLOYMENT_TARGET': '([^']+)',[^\n]*\n", text)
        if not m:
            raise RuntimeError("[patch_tvos] common.gypi: MACOSX_DEPLOYMENT_TARGET not found")
        mac_ver = m.group(2)
        text = text[: m.start()] + text[m.end() :]
        anchor = "        'target_conditions': [\n"
        # Find the target_conditions inside the OS=="mac" block (nearest after removal offset)
        idx = text.find(anchor, max(0, m.start() - 200))
        if idx == -1:
            raise RuntimeError("[patch_tvos] common.gypi: OS==mac target_conditions not found")
        insert = (
            "          ['procursus_target_ios==0 or _toolset==\"host\"', {\n"
            "            'xcode_settings': {\n"
            f"              'MACOSX_DEPLOYMENT_TARGET': '{mac_ver}',\n"
            "            },\n"
            "          }],\n"
        )
        pos = idx + len(anchor)
        text = text[:pos] + insert + text[pos:]
        p.write_text(text, encoding="utf-8")


def patch_uv_gyp(root: pathlib.Path) -> None:
    replace_exact(
        root / "deps/uv/uv.gyp",
        """      'target_name': 'libuv',
      'toolsets': ['host', 'target'],
      'type': '<(uv_library)',""",
        """      'target_name': 'libuv',
      'toolsets': ['host', 'target'],
      'type': '<(uv_library)',
      'product_name': 'uv_bundled',""",
        label="rename bundled host libuv product",
    )


def patch_v8_gypfiles(root: pathlib.Path) -> None:
    tc = root / "tools/v8_gypfiles/toolchain.gypi"
    if "'procursus_target_ios%': 0," not in tc.read_text(encoding="utf-8"):
        replace_exact(
            tc,
            "    'coverage%': 0,\n",
            "    'coverage%': 0,\n    'procursus_target_ios%': 0,\n",
            label="declare procursus_target_ios in toolchain.gypi",
        )
    replace_exact(
        tc,
        """      ['OS=="mac"', {
        'defines': [
          'V8_HAVE_TARGET_OS',
          'V8_TARGET_OS_MACOS',
        ]
      }],""",
        """      ['OS=="mac" and procursus_target_ios==0', {
        'defines': [
          'V8_HAVE_TARGET_OS',
          'V8_TARGET_OS_MACOS',
        ]
      }],
      ['OS=="mac" and procursus_target_ios==1', {
        'defines': [
          'V8_HAVE_TARGET_OS',
          'V8_TARGET_OS_IOS',
        ]
      }],""",
        label="define V8_TARGET_OS_IOS when procursus_target_ios==1",
    )

    ft = root / "tools/v8_gypfiles/features.gypi"
    if "'procursus_target_ios%': 0," not in ft.read_text(encoding="utf-8"):
        replace_exact(
            ft,
            "    'v8_target_arch%': '<(target_arch)',\n",
            "    'v8_target_arch%': '<(target_arch)',\n    'procursus_target_ios%': 0,\n",
            label="declare procursus_target_ios in features.gypi",
        )
    replace_exact(
        ft,
        """      ['OS == "win" or OS == "mac"', {
        # Sets -DENABLE_SYSTEM_INSTRUMENTATION. Enables OS-dependent event tracing
        'v8_enable_system_instrumentation': 1,""",
        """      ['OS == "win" or (OS == "mac" and procursus_target_ios == 0)', {
        # Sets -DENABLE_SYSTEM_INSTRUMENTATION. Enables OS-dependent event tracing
        'v8_enable_system_instrumentation': 1,""",
        label="disable v8_enable_system_instrumentation on iOS/tvOS",
    )


def patch_v8_build_config(root: pathlib.Path) -> None:
    p = root / "deps/v8/src/base/build_config.h"
    text = p.read_text(encoding="utf-8")
    if "(defined(V8_OS_MACOS) || defined(V8_OS_IOS))" not in text:
        replace_regex(
            p,
            r"#if defined\(V8_HOST_ARCH_ARM64\) &&(?: \\\n[ \t]*\(defined\(V8_OS_MACOS\) \|\| \(defined\(V8_OS_IOS\) && TARGET_OS_SIMULATOR\)\)| defined\(V8_OS_MACOS\))\n#define V8_HAS_PTHREAD_JIT_WRITE_PROTECT 1",
            (
                "// Emulate W^X on arm64 iOS/tvOS via mprotect() in platform-posix.cc.\n"
                "#if defined(V8_HOST_ARCH_ARM64) && \\\n"
                "    (defined(V8_OS_MACOS) || defined(V8_OS_IOS))\n"
                "#define V8_HAS_PTHREAD_JIT_WRITE_PROTECT 1"
            ),
            label="enable V8_HAS_PTHREAD_JIT_WRITE_PROTECT for V8_OS_IOS",
        )


def patch_v8_platform_darwin(root: pathlib.Path) -> None:
    replace_exact(
        root / "deps/v8/src/base/platform/platform-darwin.cc",
        """#if defined(V8_TARGET_OS_IOS)
#include "src/base/ios-headers.h"
#else
#include <mach/mach_vm.h>
#endif""",
        """#if defined(V8_OS_IOS)
#include "src/base/ios-headers.h"
#else
#include <mach/mach_vm.h>
#endif""",
        label="use V8_OS_IOS for ios-headers.h",
    )


def patch_v8_platform_posix(root: pathlib.Path) -> None:
    p = root / "deps/v8/src/base/platform/platform-posix.cc"
    text = p.read_text(encoding="utf-8")
    if "V8_IOS_MPROTECT_WX" in text:
        return

    replace_exact(
        p,
        "#include <cmath>\n#include <cstdlib>\n",
        "#include <cmath>\n#include <cstdlib>\n#include <utility>\n#include <vector>\n",
        label="add utility & vector headers",
    )
    replace_exact(
        p,
        "#if defined(V8_TARGET_OS_MACOS) && V8_HOST_ARCH_ARM64",
        "#if (defined(V8_TARGET_OS_MACOS) || defined(V8_TARGET_OS_IOS)) && V8_HOST_ARCH_ARM64",
        label="use 16KB page size for iOS/tvOS snapshots",
        count=2,
    )
    replace_exact(
        p,
        "#if V8_OS_DARWIN\n  // MAP_JIT is required",
        "#if V8_OS_DARWIN && !defined(V8_OS_IOS)\n  // MAP_JIT is required",
        label="disable MAP_JIT on iOS/tvOS",
    )

    wx_helpers = """#if V8_HAS_PTHREAD_JIT_WRITE_PROTECT && defined(V8_OS_IOS) && \\
    (!defined(TARGET_OS_SIMULATOR) || !TARGET_OS_SIMULATOR)
#define V8_IOS_MPROTECT_WX 1
#else
#define V8_IOS_MPROTECT_WX 0
#endif

#if V8_IOS_MPROTECT_WX
pthread_mutex_t g_ios_jit_mutex = PTHREAD_MUTEX_INITIALIZER;
int g_ios_jit_writers = 0;
std::vector<std::pair<uintptr_t, uintptr_t>>* g_ios_jit_regions = nullptr;

std::vector<std::pair<uintptr_t, uintptr_t>>& GetIosJitRegionsLocked() {
  if (!g_ios_jit_regions) {
    g_ios_jit_regions = new std::vector<std::pair<uintptr_t, uintptr_t>>();
  }
  return *g_ios_jit_regions;
}

void UnregisterIosJitRegionLocked(uintptr_t start, uintptr_t end) {
  if (start >= end || !g_ios_jit_regions) return;
  auto& regions = *g_ios_jit_regions;
  std::vector<std::pair<uintptr_t, uintptr_t>> next;
  next.reserve(regions.size() + 1);
  for (const auto& r : regions) {
    if (r.second <= start || r.first >= end) {
      next.push_back(r);
    } else {
      if (r.first < start) next.emplace_back(r.first, start);
      if (r.second > end) next.emplace_back(end, r.second);
    }
  }
  regions.swap(next);
}

void RegisterIosJitRegionLocked(uintptr_t start, uintptr_t end) {
  if (start >= end) return;
  auto& regions = GetIosJitRegionsLocked();
  std::vector<std::pair<uintptr_t, uintptr_t>> next;
  next.reserve(regions.size() + 1);
  bool inserted = false;
  for (const auto& r : regions) {
    if (r.second < start) {
      next.push_back(r);
    } else if (end < r.first) {
      if (!inserted) {
        next.emplace_back(start, end);
        inserted = true;
      }
      next.push_back(r);
    } else {
      if (r.first < start) start = r.first;
      if (r.second > end) end = r.second;
    }
  }
  if (!inserted) {
    next.emplace_back(start, end);
  }
  regions.swap(next);
}

int CurrentIosJitProtLocked() {
  return g_ios_jit_writers > 0 ? (PROT_READ | PROT_WRITE)
                               : (PROT_READ | PROT_EXEC);
}
#endif  // V8_IOS_MPROTECT_WX

void* Allocate(void* hint, size_t size, OS::MemoryPermission access,
               PageType page_type) {
  int prot = GetProtectionFromMemoryPermission(access);
  int flags = GetFlagsForMemoryPermission(access, page_type);
#if V8_IOS_MPROTECT_WX
  if (access == OS::MemoryPermission::kReadWriteExecute) {
    pthread_mutex_lock(&g_ios_jit_mutex);
    prot = CurrentIosJitProtLocked();
    void* result = mmap(hint, size, prot, flags, kMmapFd, kMmapFdOffset);
    if (result != MAP_FAILED) {
      uintptr_t start = reinterpret_cast<uintptr_t>(result);
      RegisterIosJitRegionLocked(start, start + size);
    }
    pthread_mutex_unlock(&g_ios_jit_mutex);
    if (result == MAP_FAILED) return nullptr;
    return result;
  }
#endif"""

    replace_exact(
        p,
        """void* Allocate(void* hint, size_t size, OS::MemoryPermission access,
               PageType page_type) {
  int prot = GetProtectionFromMemoryPermission(access);
  int flags = GetFlagsForMemoryPermission(access, page_type);""",
        wx_helpers,
        label="hook Allocate for W^X emulation",
    )

    replace_exact(
        p,
        """void OS::Free(void* address, size_t size) {
  DCHECK_EQ(0, reinterpret_cast<uintptr_t>(address) % AllocatePageSize());
  DCHECK_EQ(0, size % AllocatePageSize());
  CHECK_EQ(0, munmap(address, size));
}""",
        """void OS::Free(void* address, size_t size) {
  DCHECK_EQ(0, reinterpret_cast<uintptr_t>(address) % AllocatePageSize());
  DCHECK_EQ(0, size % AllocatePageSize());
#if V8_IOS_MPROTECT_WX
  pthread_mutex_lock(&g_ios_jit_mutex);
  uintptr_t start = reinterpret_cast<uintptr_t>(address);
  UnregisterIosJitRegionLocked(start, start + size);
  CHECK_EQ(0, munmap(address, size));
  pthread_mutex_unlock(&g_ios_jit_mutex);
#else
  CHECK_EQ(0, munmap(address, size));
#endif
}""",
        label="hook OS::Free",
    )

    replace_exact(
        p,
        """void OS::Release(void* address, size_t size) {
  DCHECK_EQ(0, reinterpret_cast<uintptr_t>(address) % CommitPageSize());
  DCHECK_EQ(0, size % CommitPageSize());
  CHECK_EQ(0, munmap(address, size));
}""",
        """void OS::Release(void* address, size_t size) {
  DCHECK_EQ(0, reinterpret_cast<uintptr_t>(address) % CommitPageSize());
  DCHECK_EQ(0, size % CommitPageSize());
#if V8_IOS_MPROTECT_WX
  pthread_mutex_lock(&g_ios_jit_mutex);
  uintptr_t start = reinterpret_cast<uintptr_t>(address);
  UnregisterIosJitRegionLocked(start, start + size);
  CHECK_EQ(0, munmap(address, size));
  pthread_mutex_unlock(&g_ios_jit_mutex);
#else
  CHECK_EQ(0, munmap(address, size));
#endif
}""",
        label="hook OS::Release",
    )

    replace_exact(
        p,
        """  int prot = GetProtectionFromMemoryPermission(access);
  int ret = mprotect(address, size, prot);""",
        """  int prot = GetProtectionFromMemoryPermission(access);
#if V8_IOS_MPROTECT_WX
  int ret;
  pthread_mutex_lock(&g_ios_jit_mutex);
  uintptr_t start = reinterpret_cast<uintptr_t>(address);
  if (access == OS::MemoryPermission::kReadWriteExecute) {
    prot = CurrentIosJitProtLocked();
    ret = mprotect(address, size, prot);
    if (ret == 0) {
      RegisterIosJitRegionLocked(start, start + size);
    }
  } else {
    UnregisterIosJitRegionLocked(start, start + size);
    ret = mprotect(address, size, prot);
  }
  pthread_mutex_unlock(&g_ios_jit_mutex);
#else
  int ret = mprotect(address, size, prot);
#endif""",
        label="hook OS::SetPermissions",
    )

    replace_regex(
        p,
        r"""bool OS::RecommitPages\(void\* address, size_t size, MemoryPermission access\) \{
  DCHECK_EQ\(0, reinterpret_cast<uintptr_t>\(address\) % CommitPageSize\(\)\);
  DCHECK_EQ\(0, size % CommitPageSize\(\)\);

#if defined\(V8_OS_DARWIN\)
  while \(madvise\(address, size, MADV_FREE_REUSE\) == -1 && errno == EAGAIN\) \{
  \}(?:
  return true;
#else
  return SetPermissions\(address, size, access\);
#endif  // defined\(V8_OS_DARWIN\)|
#endif  // defined\(V8_OS_DARWIN\)
  return true;)
\}""",
        """bool OS::RecommitPages(void* address, size_t size, MemoryPermission access) {
  DCHECK_EQ(0, reinterpret_cast<uintptr_t>(address) % CommitPageSize());
  DCHECK_EQ(0, size % CommitPageSize());

#if V8_IOS_MPROTECT_WX
  while (madvise(address, size, MADV_FREE_REUSE) == -1 && errno == EAGAIN) {
  }
  return SetPermissions(address, size, access);
#elif defined(V8_OS_DARWIN)
  while (madvise(address, size, MADV_FREE_REUSE) == -1 && errno == EAGAIN) {
  }
  return true;
#else
  return SetPermissions(address, size, access);
#endif
}""",
        label="hook OS::RecommitPages for iOS/tvOS W^X",
    )

    replace_regex(
        p,
        r"""  void\* ret = mmap\(address, size, PROT_NONE,
                   MAP_FIXED \| MAP_ANONYMOUS \| MAP_PRIVATE, -1, 0\);
  if \(V8_UNLIKELY\(ret == MAP_FAILED\)\) \{
(?:    // Decommitting pages can fail if the limit of VMAs is exceeded\.\n)?    CHECK_EQ\(ENOMEM, errno\);
    return false;
  \}
  CHECK_EQ\(ret, address\);
  return true;
\}
#endif  // !defined\(_AIX\)""",
        """#if V8_IOS_MPROTECT_WX
  pthread_mutex_lock(&g_ios_jit_mutex);
  uintptr_t start = reinterpret_cast<uintptr_t>(address);
  UnregisterIosJitRegionLocked(start, start + size);
  void* ret = mmap(address, size, PROT_NONE,
                   MAP_FIXED | MAP_ANONYMOUS | MAP_PRIVATE, -1, 0);
  if (V8_UNLIKELY(ret == MAP_FAILED)) {
    int err = errno;
    if (err == EINVAL || err == EACCES) {
      int mret = mprotect(address, size, PROT_NONE);
      pthread_mutex_unlock(&g_ios_jit_mutex);
      if (mret != 0 && errno != EACCES) {
        CHECK_EQ(ENOMEM, errno);
        return false;
      }
      int adv;
      do {
        adv = madvise(address, size, MADV_FREE_REUSABLE);
      } while (adv != 0 && errno == EAGAIN);
      if (adv != 0) {
        madvise(address, size, MADV_FREE);
      }
      return true;
    }
    pthread_mutex_unlock(&g_ios_jit_mutex);
    CHECK_EQ(ENOMEM, err);
    return false;
  }
  pthread_mutex_unlock(&g_ios_jit_mutex);
  CHECK_EQ(ret, address);
  return true;
#else
  void* ret = mmap(address, size, PROT_NONE,
                   MAP_FIXED | MAP_ANONYMOUS | MAP_PRIVATE, -1, 0);
  if (V8_UNLIKELY(ret == MAP_FAILED)) {
    CHECK_EQ(ENOMEM, errno);
    return false;
  }
  CHECK_EQ(ret, address);
  return true;
#endif
}

#if V8_IOS_MPROTECT_WX
V8_BASE_EXPORT void SetJitWriteProtected(int enable) {
  pthread_mutex_lock(&g_ios_jit_mutex);
  if (enable == 0) {
    if (++g_ios_jit_writers == 1 && g_ios_jit_regions) {
      for (const auto& r : *g_ios_jit_regions) {
        CHECK_EQ(0, mprotect(reinterpret_cast<void*>(r.first),
                             r.second - r.first, PROT_READ | PROT_WRITE));
      }
    }
  } else {
    if (g_ios_jit_writers > 0 && --g_ios_jit_writers == 0 && g_ios_jit_regions) {
      for (const auto& r : *g_ios_jit_regions) {
        CHECK_EQ(0, mprotect(reinterpret_cast<void*>(r.first),
                             r.second - r.first, PROT_READ | PROT_EXEC));
      }
    }
  }
  pthread_mutex_unlock(&g_ios_jit_mutex);
}
#endif  // V8_IOS_MPROTECT_WX
#endif  // !defined(_AIX)""",
        label="hook OS::DecommitPages and define SetJitWriteProtected for iOS/tvOS",
    )


def patch_v8_arm64_features(root: pathlib.Path) -> None:
    p = root / "deps/v8/src/codegen/arm64/assembler-arm64.cc"
    replace_exact(
        p,
        """#if defined(__ARM_FEATURE_DOTPROD)
  features |= 1u << DOTPROD;
#endif
#if defined(__ARM_FEATURE_ATOMICS)
  features |= 1u << LSE;
#endif""",
        """#if defined(__ARM_FEATURE_DOTPROD) && !defined(V8_TARGET_OS_IOS)
  features |= 1u << DOTPROD;
#endif
#if defined(__ARM_FEATURE_ATOMICS) && !defined(V8_TARGET_OS_IOS)
  features |= 1u << LSE;
#endif""",
        label="disable compile-time DOTPROD/LSE assumptions on iOS/tvOS",
    )


def patch_v8_flags(root: pathlib.Path) -> None:
    replace_exact(
        root / "deps/v8/src/flags/flag-definitions.h",
        'DEFINE_BOOL(single_threaded, false, "disable the use of background tasks")',
        """#if defined(V8_OS_IOS) && (!defined(TARGET_OS_SIMULATOR) || !TARGET_OS_SIMULATOR)
DEFINE_BOOL(single_threaded, true, "disable the use of background tasks")
#else
DEFINE_BOOL(single_threaded, false, "disable the use of background tasks")
#endif""",
        label="default single_threaded on iOS/tvOS",
    )


def patch_v8_icu_regexp(root: pathlib.Path) -> None:
    p1 = root / "deps/v8/src/regexp/gen-regexp-special-case.cc"
    if "if (c >= static_cast<UChar32>(kNonBmpStart))" not in p1.read_text(encoding="utf-8"):
        replace_exact(
            p1,
            """        if (c == i) {
          continue;
        }
        UChar32 other_canonical = RegExpCaseFolding::Canonicalize(c);""",
            """        if (c == i) {
          continue;
        }
        if (c >= static_cast<UChar32>(kNonBmpStart)) {
          class_has_non_matching_canonical_char = true;
          ignore.add(c);
          continue;
        }
        UChar32 other_canonical = RegExpCaseFolding::Canonicalize(c);""",
            label="handle non-BMP case folding in ICU 78/79",
        )

    p2 = root / "deps/v8/src/regexp/regexp-compiler.cc"
    if "if (cu > 0xffff) break;" not in p2.read_text(encoding="utf-8"):
        replace_regex(
            p2,
            r"(if \(one_byte_subject && cu > String::kMaxOneByteCharCode\) (?:break|continue);)",
            r"\1\n      if (cu > 0xffff) break;",
            label="clamp non-BMP code points in regexp-compiler.cc",
        )


def patch_v8_trap_handler(root: pathlib.Path) -> None:
    p = root / "deps/v8/src/trap-handler/trap-handler.h"
    text = p.read_text(encoding="utf-8")
    if "V8_OS_DARWIN && !V8_OS_IOS" in text:
        return
    replace_regex(
        p,
        r"(#elif V8_TARGET_ARCH_ARM64 && V8_HOST_ARCH_ARM64 &&[^\n]*(?:\n[^\n]*)?)V8_OS_DARWIN",
        r"\1(V8_OS_DARWIN && !V8_OS_IOS)",
        label="disable arm64 trap handler on V8_OS_IOS",
    )


def patch_child_process(root: pathlib.Path, memo_prefix: str) -> None:
    if not memo_prefix:
        return
    replace_exact(
        root / "lib/child_process.js",
        "        file = '/bin/sh';",
        f"        file = '{memo_prefix}/bin/sh';",
        label="use rootless /bin/sh prefix",
    )


def patch_node_cc(root: pathlib.Path) -> None:
    replace_exact(
        root / "src/node.cc",
        """#if defined(__APPLE__) || defined(__linux__) || defined(_WIN32)
#define NODE_USE_V8_WASM_TRAP_HANDLER 1""",
        """#if defined(__APPLE__)
#include <TargetConditionals.h>
#endif

#if (defined(__APPLE__) && !TARGET_OS_IPHONE) || defined(__linux__) || \\
    defined(_WIN32)
#define NODE_USE_V8_WASM_TRAP_HANDLER 1""",
        label="disable wasm trap handler on TARGET_OS_IPHONE/tvOS",
    )


def patch_crypto_context(root: pathlib.Path) -> None:
    p = root / "src/crypto/crypto_context.cc"
    text = p.read_text(encoding="utf-8")
    if "#include <Security/Security.h>" not in text:
        # Node 20 does not include Security/Security.h for system CA certs
        return
    if "defined(__APPLE__) && !TARGET_OS_IPHONE" in text:
        return

    replace_exact(
        p,
        """#ifdef __APPLE__
#include <Security/Security.h>
#endif""",
        """#ifdef __APPLE__
#include <TargetConditionals.h>
#if !TARGET_OS_IPHONE
#include <Security/Security.h>
#endif
#endif""",
        label="guard Security/Security.h",
    )
    replace_exact(
        p,
        """#ifdef __APPLE__
TrustStatus IsTrustDictionaryTrustedForPolicy(""",
        """#if defined(__APPLE__) && !TARGET_OS_IPHONE
TrustStatus IsTrustDictionaryTrustedForPolicy(""",
        label="guard macOS keychain trust helpers",
    )
    replace_exact(
        p,
        """  CFRelease(curr_anchors);
}
#endif  // __APPLE__""",
        """  CFRelease(curr_anchors);
}
#endif  // defined(__APPLE__) && !TARGET_OS_IPHONE""",
        label="guard macOS keychain trust helper endif",
    )
    replace_exact(
        p,
        """static std::vector<X509*> InitializeSystemStoreCertificates() {
  std::vector<X509*> system_store_certs;
#ifdef __APPLE__
  ReadMacOSKeychainCertificates(&system_store_certs);
#endif
#ifdef _WIN32
  ReadWindowsCertificates(&system_store_certs);
#endif
#if !defined(__APPLE__) && !defined(_WIN32)
  GetOpenSSLSystemCertificates(&system_store_certs);
#endif""",
        """static std::vector<X509*> InitializeSystemStoreCertificates() {
  std::vector<X509*> system_store_certs;
#if defined(__APPLE__) && !TARGET_OS_IPHONE
  ReadMacOSKeychainCertificates(&system_store_certs);
#endif
#ifdef _WIN32
  ReadWindowsCertificates(&system_store_certs);
#endif
#if (!defined(__APPLE__) || TARGET_OS_IPHONE) && !defined(_WIN32)
  GetOpenSSLSystemCertificates(&system_store_certs);
#endif""",
        label="use OpenSSL system certs on iOS/tvOS",
    )


def patch_openssl4_const(root: pathlib.Path) -> None:
    # Node 22: src/crypto/crypto_x509.cc
    x509 = root / "src/crypto/crypto_x509.cc"
    if x509.exists() and "template <X509_NAME* get_name(const X509*)>" in x509.read_text(encoding="utf-8"):
        replace_exact(
            x509,
            """template <X509_NAME* get_name(const X509*)>
static MaybeLocal<Value> GetX509NameObject(Environment* env,
                                           const X509View& cert) {
  X509_NAME* name = get_name(cert.get());""",
            """template <auto get_name>
static MaybeLocal<Value> GetX509NameObject(Environment* env,
                                           const X509View& cert) {
  const X509_NAME* name = get_name(cert.get());""",
            label="OpenSSL 4.0 const X509_NAME in crypto_x509.cc",
        )
        replace_exact(
            x509,
            "    X509_NAME_ENTRY* entry = X509_NAME_get_entry(name, i);",
            "    const X509_NAME_ENTRY* entry = X509_NAME_get_entry(name, i);",
            label="OpenSSL 4.0 const X509_NAME_ENTRY in crypto_x509.cc",
        )

    # Node 20: src/crypto/crypto_common.cc + crypto_common.h
    common = root / "src/crypto/crypto_common.cc"
    common_h = root / "src/crypto/crypto_common.h"
    if common.exists() and "PrintLatin1AltName" in common.read_text(encoding="utf-8"):
        replace_exact(
            common,
            """  PrintAltName(out, reinterpret_cast<const char*>(name->data), name->length,
               false, safe_prefix);""",
            """  PrintAltName(out, reinterpret_cast<const char*>(ASN1_STRING_get0_data(name)),
               ASN1_STRING_length(name), false, safe_prefix);""",
            label="OpenSSL 4.0 opaque ASN1_IA5STRING in crypto_common.cc",
        )
        replace_exact(
            common,
            """  PrintAltName(out, reinterpret_cast<const char*>(name->data), name->length,
               true, safe_prefix);""",
            """  PrintAltName(out, reinterpret_cast<const char*>(ASN1_STRING_get0_data(name)),
               ASN1_STRING_length(name), true, safe_prefix);""",
            label="OpenSSL 4.0 opaque ASN1_UTF8STRING in crypto_common.cc",
        )
        replace_exact(
            common,
            """    const ASN1_OCTET_STRING* ip = gen->d.ip;
    const unsigned char* b = ip->data;
    if (ip->length == 4) {
      BIO_printf(out.get(), "%d.%d.%d.%d", b[0], b[1], b[2], b[3]);
    } else if (ip->length == 16) {
      for (unsigned int j = 0; j < 8; j++) {
        uint16_t pair = (b[2 * j] << 8) | b[2 * j + 1];
        BIO_printf(out.get(), (j == 0) ? "%X" : ":%X", pair);
      }
    } else {
#if OPENSSL_VERSION_MAJOR >= 3
      BIO_printf(out.get(), "<invalid length=%d>", ip->length);""",
            """    const ASN1_OCTET_STRING* ip = gen->d.ip;
    const unsigned char* b = ASN1_STRING_get0_data(ip);
    const int ip_len = ASN1_STRING_length(ip);
    if (ip_len == 4) {
      BIO_printf(out.get(), "%d.%d.%d.%d", b[0], b[1], b[2], b[3]);
    } else if (ip_len == 16) {
      for (unsigned int j = 0; j < 8; j++) {
        uint16_t pair = (b[2 * j] << 8) | b[2 * j + 1];
        BIO_printf(out.get(), (j == 0) ? "%X" : ":%X", pair);
      }
    } else {
#if OPENSSL_VERSION_MAJOR >= 3
      BIO_printf(out.get(), "<invalid length=%d>", ip_len);""",
            label="OpenSSL 4.0 opaque ASN1_OCTET_STRING in crypto_common.cc",
        )
        replace_exact(
            common,
            "bool SafeX509SubjectAltNamePrint(const BIOPointer& out, X509_EXTENSION* ext) {",
            "bool SafeX509SubjectAltNamePrint(const BIOPointer& out, const X509_EXTENSION* ext) {",
            label="OpenSSL 4.0 const X509_EXTENSION in SafeX509SubjectAltNamePrint",
        )
        replace_exact(
            common,
            "bool SafeX509InfoAccessPrint(const BIOPointer& out, X509_EXTENSION* ext) {",
            "bool SafeX509InfoAccessPrint(const BIOPointer& out, const X509_EXTENSION* ext) {",
            label="OpenSSL 4.0 const X509_EXTENSION in SafeX509InfoAccessPrint",
        )
        replace_exact(
            common,
            "  X509_EXTENSION* ext = X509_get_ext(cert, index);",
            "  const X509_EXTENSION* ext = X509_get_ext(cert, index);",
            label="OpenSSL 4.0 const X509_get_ext in crypto_common.cc",
            count=2,
        )
        if common_h.exists():
            replace_exact(
                common_h,
                "bool SafeX509SubjectAltNamePrint(const BIOPointer& out, X509_EXTENSION* ext);",
                "bool SafeX509SubjectAltNamePrint(const BIOPointer& out, const X509_EXTENSION* ext);",
                label="OpenSSL 4.0 const X509_EXTENSION in crypto_common.h",
            )
    if common.exists() and "template <X509_NAME* get_name(const X509*)>" in common.read_text(encoding="utf-8"):
        replace_exact(
            common,
            "X509_NAME* issuer_name = X509_get_issuer_name(cert);",
            "const X509_NAME* issuer_name = X509_get_issuer_name(cert);",
            label="OpenSSL 4.0 const issuer_name in crypto_common.cc",
        )
        replace_exact(
            common,
            """template <X509_NAME* get_name(const X509*)>
static MaybeLocal<Value> GetX509NameObject(Environment* env, X509* cert) {
  X509_NAME* name = get_name(cert);""",
            """template <auto get_name>
static MaybeLocal<Value> GetX509NameObject(Environment* env, X509* cert) {
  const X509_NAME* name = get_name(cert);""",
            label="OpenSSL 4.0 const X509_NAME in crypto_common.cc",
        )
        replace_exact(
            common,
            "X509_NAME_ENTRY* entry = X509_NAME_get_entry(name, i);",
            "const X509_NAME_ENTRY* entry = X509_NAME_get_entry(name, i);",
            label="OpenSSL 4.0 const X509_NAME_ENTRY in crypto_common.cc",
        )


def main() -> int:
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <node-source-dir> [memo-prefix]", file=sys.stderr)
        return 2
    root = pathlib.Path(sys.argv[1]).resolve()
    memo_prefix = sys.argv[2] if len(sys.argv) >= 3 else "/var/jb"

    patch_configure_py(root)
    patch_node_gyp(root)
    patch_node_gypi(root)
    patch_common_gypi(root)
    patch_uv_gyp(root)
    patch_v8_gypfiles(root)
    patch_v8_build_config(root)
    patch_v8_platform_darwin(root)
    patch_v8_platform_posix(root)
    patch_v8_arm64_features(root)
    patch_v8_flags(root)
    patch_v8_icu_regexp(root)
    patch_v8_trap_handler(root)
    patch_child_process(root, memo_prefix)
    patch_node_cc(root)
    patch_crypto_context(root)
    patch_openssl4_const(root)

    print(f"[patch_tvos] Successfully patched {root} (MEMO_PREFIX={memo_prefix})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
