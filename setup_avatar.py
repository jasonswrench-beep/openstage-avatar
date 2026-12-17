# SPDX-License-Identifier: Apache-2.0
"""Build the branded Windows entry point. Leave the original MSI intact."""
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import uuid

BRAND = Path(__file__).resolve().parent / 'branding'
ICON = BRAND / 'OpenStage_Avatar.ico'


def package_info(msi, namespace):
    # Use the actual MSI metadata, including when building from an older scaffold.
    import audit68 as audit
    with audit.handle(audit.api.MsiOpenDatabaseW, str(msi), None) as db:
        props = dict(audit.rows(db, 'Property', 'Property Value'))
        if uuid.UUID(props['UpgradeCode']) != namespace:
            raise ValueError('Unexpected MSI upgrade family')
        shortcuts = dict(audit.rows(db, 'Shortcut', 'Shortcut Icon_'))
        for key in ('ApplicationDesktopShortcut', 'ApplicationStartMenuShortcut', 'AvatarStandaloneShortcut'):
            if shortcuts.get(key) != 'ProductIcon':
                raise ValueError('Rebuild WiX layout for ' + key)
        if props.get('ARPPRODUCTICON') != 'ProductIcon':
            raise ValueError('Missing installed app icon')
        expected = ICON.read_bytes()
        query = "SELECT `Data` FROM `Icon` WHERE `Name`='ProductIcon'"
        for rec in audit.records(db, query):
            buf = audit.c.create_string_buffer(len(expected) + 1)
            size = audit.DWORD(len(buf))
            audit.check(audit.api.MsiRecordReadStream(rec, 1, buf, audit.ref(size)))
            if buf.raw[:size.value] == expected:
                return props['ProductName'], props['ProductVersion']
        raise ValueError('Rebuild the MSI with the current Avatar icon')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_setup(exe, msi, wix, work):
    # The WiX 3 Burn stub precedes the compressed installer. Check every ICO image.
    with exe.open('rb') as stream:
        stub = stream.read(1024 * 1024)
    icon = ICON.read_bytes()
    reserved, kind, count = struct.unpack_from('<HHH', icon)
    if (reserved, kind) != (0, 1) or not count:
        raise ValueError('Invalid Windows icon')
    for i in range(count):
        length, offset = struct.unpack_from('<II', icon, 6 + i * 16 + 8)
        if not length or offset + length > len(icon) or icon[offset:offset+length] not in stub:
            raise ValueError('Setup is missing an Avatar icon resolution')
    unpacked = work / 'extracted'
    subprocess.run([wix/'dark.exe', '-nologo', '-x', unpacked, exe], cwd=work, check=True)
    if (unpacked/'UX/logo.png').read_bytes() != (BRAND/'64x64.png').read_bytes():
        raise ValueError('Setup dialog logo mismatch')
    if digest(unpacked/'AttachedContainer'/msi.name) != digest(msi):
        raise ValueError('Embedded installer differs from the input MSI')
    print('PASS setup icon, dialog logo and embedded MSI', flush=True)


def build_setup(msi, wix, license_file, namespace):
    name, version = package_info(msi, namespace)
    output = msi.with_name(msi.stem + '-Setup.exe')
    # Preserve a separate, stable bundle upgrade code for each review family.
    with tempfile.TemporaryDirectory(dir=msi.parent) as tmp:
        work = Path(tmp)
        exe = work / output.name
        subprocess.run([wix/'candle.exe', '-nologo', '-ext', 'WixBalExtension',
                        '-dProductName=' + name, '-dProductVersion=' + version,
                        '-dBundleUpgradeCode=' + str(uuid.uuid5(namespace, 'AvatarSetup')),
                        '-dBrandDir=' + str(BRAND), '-dLicenseFile=' + str(license_file),
                        '-dPackagePath=' + str(msi), BRAND/'AvatarSetup.wxs'],
                       cwd=work, check=True)
        subprocess.run([wix/'light.exe', '-nologo', '-ext', 'WixBalExtension',
                        '-ct', '1', '-out', exe, 'AvatarSetup.wixobj'], cwd=work, check=True)
        verify_setup(exe, msi, wix, work)
        exe.replace(output)
    print('Branded setup', output, digest(output), flush=True)
    return output
