"""Apply two small local compatibility edits to the pinned upstream checkout."""
import argparse
import subprocess

from workspace import workspace


PIN = "b46b0cf7b5a252b422afd8c6f87f53b9f466bf60"
EDITS = {
    "SoulsFormats/Formats/DCX.cs": [
        ('DecompressDCXKRAK(BinaryReaderEx br, DcxKrakCompressionInfo compression)\n        {\n            br.AssertASCII("DCX\\0");\n            br.AssertInt32(0x11000);',
         'DecompressDCXKRAK(BinaryReaderEx br, DcxKrakCompressionInfo compression)\n        {\n            br.AssertASCII("DCX\\0");\n            br.AssertInt32(0x11000, 0x1000);'),
    ],
    "SoulsFormats/Utilities/Compression/Oodle/OodleCompressor.cs": [
        ('IntPtr setPrintf = InteropNativeLibrary.GetExport(handle, "OodleCore_Plugins_SetPrintf");',
         'InteropNativeLibrary.TryGetExport(handle, "OodleCore_Plugins_SetPrintf", out IntPtr setPrintf);'),
        ("IntPtr printf = ((delegate* unmanaged<IntPtr, IntPtr>)setPrintf)(IntPtr.Zero);",
         "IntPtr printf = setPrintf == IntPtr.Zero ? IntPtr.Zero : ((delegate* unmanaged<IntPtr, IntPtr>)setPrintf)(IntPtr.Zero);"),
        ("((delegate* unmanaged<IntPtr, IntPtr>)setPrintf)(printf);",
         "if (setPrintf != IntPtr.Zero) ((delegate* unmanaged<IntPtr, IntPtr>)setPrintf)(printf);"),
    ],
}


def apply(root):
    checkout = workspace(root) / "tools/SoulsFormatsNEXT"
    revision = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if revision != PIN:
        raise ValueError("Different SoulsFormatsNEXT revision; inspect compatibility before using")
    pending = {}
    for relative, edits in EDITS.items():
        path = checkout / relative
        text = path.read_text(encoding="utf-8-sig")
        for before, after in edits:
            if text.count(after) == 1:
                continue
            if text.count(before) != 1:
                raise ValueError(f"Unexpected compatibility source shape: {relative}")
            text = text.replace(before, after)
        pending[path] = text
    # Validate all edits before writing; upstream files stay local.
    for path, text in pending.items():
        path.write_bytes(text.encode("utf-8"))
    print("Verified local SoulsFormatsNEXT KRAK and optional Oodle export compatibility.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    apply(parser.parse_args().workspace)
