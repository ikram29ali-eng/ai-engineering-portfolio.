"""Verify a source-built Relay wheel against the pinned source and loaded extension."""
import argparse
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

from experiment import BASELINE


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify(source, git_repository, wheel):
    from nemo_relay import _native

    entries = subprocess.check_output(['git', '-C', str(git_repository), 'ls-tree', '-rz', BASELINE])
    files_checked = 0
    line_endings = []
    for entry in entries.split(b'\0'):
        if not entry:
            continue
        metadata, raw_path = entry.split(b'\t', 1)
        mode, kind, expected = metadata.split()
        assert kind == b'blob', metadata
        relative_path = raw_path.decode()
        path = source / relative_path
        data = str(path.readlink()).encode() if path.is_symlink() else path.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        if actual != expected.decode():
            # Git can materialize explicit eol=crlf attributes when archiving or checking out.
            attributes = subprocess.check_output(
                ['git', '-C', str(git_repository), 'show', BASELINE + ':.gitattributes'])
            assert relative_path.endswith('.cmd') and b'*.cmd text eol=crlf' in attributes, relative_path
            canonical = data.replace(b'\r\n', b'\n')
            actual = hashlib.sha1(b'blob ' + str(len(canonical)).encode() + b'\0' + canonical).hexdigest()
            assert actual == expected.decode(), relative_path
            line_endings.append(relative_path)
        files_checked += 1
    native_path = Path(_native.__file__)
    native_bytes = native_path.read_bytes()
    with zipfile.ZipFile(wheel) as archive:
        native_names = [name for name in archive.namelist()
                        if name.startswith('nemo_relay/_native.') and name.endswith(('.so', '.pyd'))]
        assert len(native_names) == 1, native_names
        assert archive.read(native_names[0]) == native_bytes, 'loaded extension differs from wheel'
    wrappers_checked = 0
    for path in (source / 'python/nemo_relay').rglob('*.py'):
        installed = native_path.parent / path.relative_to(source / 'python/nemo_relay')
        assert installed.read_bytes() == path.read_bytes(), str(path.relative_to(source))
        wrappers_checked += 1
    tree = subprocess.check_output(
        ['git', '-C', str(git_repository), 'rev-parse', BASELINE + '^{tree}'], text=True).strip()
    return {
        'baseline_commit': BASELINE,
        'baseline_tree': tree,
        'tracked_source_files_checked': files_checked,
        'line_ending_only_checkout_differences': line_endings,
        'source_mismatches': [],
        'installed_python_wrappers_checked': wrappers_checked,
        'wheel_filename': wheel.name,
        'wheel_sha256': sha256(wheel.read_bytes()),
        'loaded_extension_filename': native_path.name,
        'loaded_extension_sha256': sha256(native_bytes),
        'loaded_extension_matches_wheel': True,
        'package_version': importlib.metadata.version('nemo-relay'),
        'python_version': platform.python_version(),
        'platform': platform.system(),
        'machine': platform.machine(),
        'source_hashes': {name: sha256((source / name).read_bytes())
                          for name in ['Cargo.lock', 'Cargo.toml', 'rust-toolchain.toml', 'pyproject.toml']},
        'checks': 'passed',
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--git-repository', type=Path, required=True)
    parser.add_argument('--wheel', type=Path, required=True)
    options = parser.parse_args()
    print(json.dumps(verify(options.source, options.git_repository, options.wheel), indent=2, sort_keys=True))
