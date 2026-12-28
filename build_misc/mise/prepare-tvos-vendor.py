#!/usr/bin/env python3
"""Vendor and patch Cargo crates that lack aarch64-apple-tvos support.

Patches are applied into `.tvos-vendor/` inside the mise build tree and wired
via `[patch.crates-io]` so the host Cargo registry cache stays untouched:
  1. lua-src: recognize `apple-tvos` and route `loslib.c` `system()` -> `ie_system()`.
  2. libc: expose `fork` and `exec*` on tvOS, and link `exec*` / `posix_spawn*`
     to libiosexec's `ie_*` wrappers so rootless `/var/jb` shebangs & `/bin/sh`
     work transparently from Rust's `std::process::Command`, `exec`, and `nix`.
  3. errno (0.2.x): bind `errno_location` -> `__error` on `target_os = "tvos"`.
"""

import glob
import os
import re
import shutil


def crate_ver(lock_text: str, name: str, prefix: str = "") -> str:
    matches = re.findall(
        r'name = "' + re.escape(name) + r'"\nversion = "([^"]+)"',
        lock_text,
    )
    if prefix:
        matches = [v for v in matches if v.startswith(prefix)]
    if not matches:
        raise RuntimeError(f"Crate {name!r} ({prefix}*) not found in Cargo.lock")
    return matches[0]


def vendor_crate(cargo_home: str, lock_text: str, name: str, dst: str, prefix: str = "") -> None:
    ver = crate_ver(lock_text, name, prefix=prefix)
    pattern = os.path.join(cargo_home, "registry", "src", "*", f"{name}-{ver}")
    matches = sorted(glob.glob(pattern))
    if not matches:
        raise RuntimeError(f"Cached crate {name}-{ver} not found under {pattern}")
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(matches[0], dst)


def patch_file(path: str, old: str, new: str, count: int = 1) -> None:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if old not in text:
        raise RuntimeError(f"Expected snippet not found in {path}: {old!r}")
    text = text.replace(old, new, count)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main() -> None:
    cargo_home = os.environ.get("CARGO_HOME", os.path.expanduser("~/.cargo"))
    with open("Cargo.lock", "r", encoding="utf-8") as f:
        lock_text = f.read()

    os.makedirs(".tvos-vendor", exist_ok=True)
    vendor_crate(cargo_home, lock_text, "lua-src", ".tvos-vendor/lua-src")
    vendor_crate(cargo_home, lock_text, "libc", ".tvos-vendor/libc")
    vendor_crate(cargo_home, lock_text, "errno", ".tvos-vendor/errno", prefix="0.2.")
    vendor_crate(cargo_home, lock_text, "sys-info", ".tvos-vendor/sys-info")

    # 1. lua-src: apple-tvos target + ie_system() in loslib.c
    patch_file(
        ".tvos-vendor/lua-src/src/lib.rs",
        'target.contains("apple-ios")',
        'target.contains("apple-ios") || target.contains("apple-tvos")',
    )
    patch_file(
        ".tvos-vendor/lua-src/lua-5.1.5/loslib.c",
        "lua_pushinteger(L, system(luaL_optstring(L, 1, NULL)));",
        "extern int ie_system(const char *);\n  lua_pushinteger(L, ie_system(luaL_optstring(L, 1, NULL)));",
    )

    # 2. libc: bind exec*/posix_spawn* to libiosexec ie_* on tvOS
    for fn in ("execl", "execle", "execlp", "execv", "execve", "execvp"):
        patch_file(
            ".tvos-vendor/libc/src/unix/mod.rs",
            f"    pub fn {fn}(",
            f'    #[cfg_attr(target_os = "tvos", link_name = "ie_{fn}")]\n    pub fn {fn}(',
        )
    for fn in ("posix_spawn", "posix_spawnp"):
        patch_file(
            ".tvos-vendor/libc/src/unix/bsd/apple/mod.rs",
            f"    pub fn {fn}(",
            f'    #[cfg_attr(target_os = "tvos", link_name = "ie_{fn}")]\n    pub fn {fn}(',
        )

    # 3. errno 0.2.x (via exec): bind errno_location -> __error on tvOS
    patch_file(
        ".tvos-vendor/errno/src/unix.rs",
        'target_os = "ios",',
        'target_os = "ios",\n                   target_os = "tvos",',
    )

    # 4. sys-info: build darwin.c for tvos
    patch_file(
        ".tvos-vendor/sys-info/build.rs",
        '"darwin" | "ios" => builder.file("c/darwin.c"),',
        '"darwin" | "ios" | "tvos" => builder.file("c/darwin.c"),',
    )

    # Wire patched crates via [patch.crates-io]
    with open("Cargo.toml", "r", encoding="utf-8") as f:
        cargo_toml = f.read()
    if "[patch.crates-io]" not in cargo_toml:
        cargo_toml += (
            "\n[patch.crates-io]\n"
            'lua-src = { path = ".tvos-vendor/lua-src" }\n'
            'libc = { path = ".tvos-vendor/libc" }\n'
            'errno = { path = ".tvos-vendor/errno" }\n'
            'sys-info = { path = ".tvos-vendor/sys-info" }\n'
        )
        with open("Cargo.toml", "w", encoding="utf-8") as f:
            f.write(cargo_toml)
    elif 'sys-info = { path = ".tvos-vendor/sys-info" }' not in cargo_toml:
        cargo_toml += 'sys-info = { path = ".tvos-vendor/sys-info" }\n'
        with open("Cargo.toml", "w", encoding="utf-8") as f:
            f.write(cargo_toml)


if __name__ == "__main__":
    main()
