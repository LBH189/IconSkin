# 用 Windows Shell 自己的渲染，把系统图标（回收站等）导成 256px 位图（BGRA，带 alpha）
# 不依赖 System.Drawing：C# 只吐原始像素，PNG 由 python/Pillow 写，避免 .NET 版本差异。
# 用法：pwsh -File extract_sysicon.ps1 -Shell "shell:::{645FF040-5081-101B-9F08-00AA002F954E}" -Out "C:\tmp\回收站.bgra"
param(
    [Parameter(Mandatory = $true)][string]$Shell,
    [Parameter(Mandatory = $true)][string]$Out,
    [int]$Size = 256
)

$code = @'
using System;
using System.Runtime.InteropServices;

public static class ShellIconRaw
{
    [StructLayout(LayoutKind.Sequential)]
    private struct SIZE { public int cx; public int cy; }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    private static extern void SHCreateItemFromParsingName(
        string pszPath, IntPtr pbc, [MarshalAs(UnmanagedType.LPStruct)] Guid riid,
        [MarshalAs(UnmanagedType.Interface)] out object ppv);

    [ComImport, Guid("bcc18b79-ba16-442f-80c4-8a59c30c463b"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IShellItemImageFactory
    {
        [PreserveSig]
        int GetImage(SIZE size, int flags, out IntPtr phbm);
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct BITMAP { public int bmType, bmWidth, bmHeight, bmWidthBytes; public short bmPlanes, bmBitsPixel; public IntPtr bmBits; }

    [StructLayout(LayoutKind.Sequential)]
    private struct BITMAPINFOHEADER
    {
        public int biSize, biWidth, biHeight; public short biPlanes, biBitCount;
        public int biCompression, biSizeImage, biXPelsPerMeter, biYPelsPerMeter, biClrUsed, biClrImportant;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct BITMAPINFO { public BITMAPINFOHEADER bmiHeader; public int bmiColors; }

    [DllImport("gdi32.dll")] private static extern IntPtr CreateCompatibleDC(IntPtr hdc);
    [DllImport("gdi32.dll")] private static extern bool DeleteDC(IntPtr hdc);
    [DllImport("gdi32.dll")] private static extern IntPtr SelectObject(IntPtr hdc, IntPtr obj);
    [DllImport("gdi32.dll")] private static extern int GetDIBits(IntPtr hdc, IntPtr hbm, uint start, uint lines, byte[] bits, ref BITMAPINFO bmi, uint usage);
    [DllImport("gdi32.dll")] private static extern int GetObject(IntPtr h, int size, out BITMAP bm);
    [DllImport("gdi32.dll")] private static extern bool DeleteObject(IntPtr h);

    public static bool Grab(string shellPath, int size, out int w, out int h, out byte[] bgra)
    {
        w = h = 0;
        bgra = new byte[0];
        object factoryObj;
        var iid = new Guid("bcc18b79-ba16-442f-80c4-8a59c30c463b");
        SHCreateItemFromParsingName(shellPath, IntPtr.Zero, iid, out factoryObj);
        var factory = (IShellItemImageFactory)factoryObj;
        SIZE sz = new SIZE(); sz.cx = size; sz.cy = size;
        IntPtr hbm;
        int hr = factory.GetImage(sz, 0x4 | 0x1, out hbm);   // ICONONLY | BIGGERSIZEOK
        if (hr != 0 || hbm == IntPtr.Zero) return false;

        IntPtr hdc = IntPtr.Zero, hOld = IntPtr.Zero;
        try
        {
            BITMAP bm;
            if (GetObject(hbm, Marshal.SizeOf(typeof(BITMAP)), out bm) == 0) return false;
            w = bm.bmWidth; h = bm.bmHeight;
            if (w <= 0 || h <= 0) return false;

            hdc = CreateCompatibleDC(IntPtr.Zero);
            hOld = SelectObject(hdc, hbm);

            var bmi = new BITMAPINFO();
            bmi.bmiHeader.biSize = Marshal.SizeOf(typeof(BITMAPINFO));
            bmi.bmiHeader.biWidth = w;
            bmi.bmiHeader.biHeight = -h;      // 顶朝上
            bmi.bmiHeader.biPlanes = 1;
            bmi.bmiHeader.biBitCount = 32;
            bmi.bmiHeader.biCompression = 0;

            int stride = w * 4;
            byte[] bits = new byte[stride * h];
            int lines = GetDIBits(hdc, hbm, 0, (uint)h, bits, ref bmi, 0);
            if (lines == 0) return false;
            bgra = bits;
            return true;
        }
        finally
        {
            if (hOld != IntPtr.Zero) SelectObject(hdc, hOld);
            if (hdc != IntPtr.Zero) DeleteDC(hdc);
            DeleteObject(hbm);
        }
    }
}
'@

Add-Type -TypeDefinition $code

$w = 0; $h = 0; $bytes = $null
$ok = [ShellIconRaw]::Grab($Shell, $Size, [ref]$w, [ref]$h, [ref]$bytes)
if (-not $ok -or $bytes -eq $null) { Write-Output 'FAIL'; exit 1 }

[IO.File]::WriteAllBytes($Out, $bytes)
Write-Output ("OK {0} {1}x{2} {3} B" -f $Out, $w, $h, $bytes.Length)
