const { app, BrowserWindow, Menu, ipcMain, dialog, shell, nativeImage } = require("electron");
const { execFile } = require("child_process");
const fs = require("fs");
const https = require("https");
const os = require("os");
const path = require("path");

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  let mainWindow = null;

  function buildPromptHtml(message, defaultValue) {
    const esc = (s) =>
      String(s)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
      *{box-sizing:border-box}
      body{margin:0;padding:18px;font:13px -apple-system,Segoe UI,Arial,sans-serif;background:#f0f4fa;color:#1b2a41;display:flex;flex-direction:column;height:100vh}
      .hdr{font-weight:700;color:#16396b;font-size:13px;margin-bottom:8px;line-height:1.4}
      input{width:100%;padding:9px 10px;border:1.5px solid #16396b;border-radius:6px;font:14px inherit;outline:none}
      input:focus{border-color:#d9730d;box-shadow:0 0 0 3px rgba(217,115,13,.2)}
      .btns{margin-top:auto;display:flex;justify-content:flex-end;gap:8px}
      button{padding:7px 16px;border-radius:6px;font-weight:700;font-size:12px;cursor:pointer;border:1px solid #cdd6e4;background:#fff;color:#16396b}
      button.ok{background:#d9730d;color:#fff;border-color:#d9730d}
    </style></head><body>
      <div class="hdr">${esc(message)}</div>
      <input id="inp" value="${esc(defaultValue)}" autofocus>
      <div class="btns">
        <button onclick="location.href='prompt://cancel'">Cancel</button>
        <button class="ok" onclick="location.href='prompt://ok/'+encodeURIComponent(document.getElementById('inp').value)">OK</button>
      </div>
      <script>
        const i=document.getElementById('inp');i.focus();i.select();
        document.addEventListener('keydown',e=>{
          if(e.key==='Enter')location.href='prompt://ok/'+encodeURIComponent(i.value);
          if(e.key==='Escape')location.href='prompt://cancel';
        });
      </script>
    </body></html>`;
  }

  ipcMain.on("maaden-alert", (event, msg) => {
    const win = BrowserWindow.fromWebContents(event.sender) || mainWindow;
    try {
      dialog.showMessageBoxSync(win || undefined, {
        type: "info",
        title: "Maaden Steel Works",
        message: String(msg || ""),
        buttons: ["OK"],
      });
    } finally {
      if (win && !win.isDestroyed()) {
        win.focus();
        event.sender.focus();
      }
      event.returnValue = true;
    }
  });

  ipcMain.on("maaden-confirm", (event, msg) => {
    const win = BrowserWindow.fromWebContents(event.sender) || mainWindow;
    let ok = false;
    try {
      const idx = dialog.showMessageBoxSync(win || undefined, {
        type: "question",
        title: "Maaden Steel Works",
        message: String(msg || ""),
        buttons: ["OK", "Cancel"],
        defaultId: 0,
        cancelId: 1,
      });
      ok = idx === 0;
    } finally {
      if (win && !win.isDestroyed()) {
        win.focus();
        event.sender.focus();
      }
      event.returnValue = ok;
    }
  });

  ipcMain.on("maaden-prompt", (event, arg) => {
    const win = BrowserWindow.fromWebContents(event.sender) || mainWindow;
    let result = null;
    let done = false;
    const pWin = new BrowserWindow({
      parent: win || undefined,
      modal: Boolean(win),
      width: 440,
      height: 170,
      resizable: false,
      minimizable: false,
      maximizable: false,
      title: "Maaden Steel Works",
      backgroundColor: "#f0f4fa",
      autoHideMenuBar: true,
      webPreferences: {
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        devTools: false,
      },
    });
    pWin.setMenuBarVisibility(false);
    pWin.webContents.on("will-navigate", (e, url) => {
      if (url.startsWith("prompt://ok/")) {
        e.preventDefault();
        result = decodeURIComponent(url.slice(12));
        pWin.close();
      } else if (url.startsWith("prompt://cancel")) {
        e.preventDefault();
        result = null;
        pWin.close();
      }
    });
    pWin.once("closed", () => {
      if (!done) {
        done = true;
        if (win && !win.isDestroyed()) {
          win.focus();
          event.sender.focus();
        }
        event.returnValue = result;
      }
    });
    pWin.loadURL("data:text/html;charset=utf-8," + encodeURIComponent(buildPromptHtml(arg.message, arg.defaultValue)));
  });

  async function renderMaadenPDF(win) {
    const art = await win.webContents.executeJavaScript(`(() => {
      const s = S();
      return { head: ART_HEAD(LOGO_WHITE), foot: ART_FOOT(s) };
    })()`);
    const headSvg = art.head.replace("<svg ", '<svg style="width:100%;height:35mm;display:block" ');
    const footSvg = art.foot.replace("<svg ", '<svg style="width:100%;height:30.5mm;display:block;position:absolute;left:0;bottom:0" ');
    const headerTemplate = `<div style="width:100%;height:35mm;margin:0;padding:0;background:transparent;-webkit-print-color-adjust:exact;print-color-adjust:exact">${headSvg}</div>`;
    const footerTemplate = `<div style="width:100%;height:31mm;margin:0;padding:0;position:relative;background:transparent;font-family:Arial,Helvetica,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact"><div style="position:absolute;top:0.2mm;right:14mm;font-size:9pt;font-weight:700;color:#1b4a8a;z-index:2">Page | <span class="pageNumber"></span> of <span class="totalPages"></span></div>${footSvg}</div>`;
    win.setBackgroundColor("#ffffff");
    try {
      return await win.webContents.printToPDF({
        printBackground: true,
        pageSize: "A4",
        preferCSSPageSize: false,
        margins: { top: 37 / 25.4, bottom: 33 / 25.4, left: 0, right: 0 },
        displayHeaderFooter: true,
        headerTemplate,
        footerTemplate,
      });
    } finally {
      win.setBackgroundColor("#f0f4fa");
    }
  }

  ipcMain.handle("maaden-save-pdf", async (event, suggestedName) => {
    const win = BrowserWindow.fromWebContents(event.sender) || mainWindow;
    if (!win) return { ok: false };
    const clean = String(suggestedName || "Maaden-Document")
      .replace(/[\\/:*?"<>|]+/g, "-")
      .replace(/\s+/g, " ")
      .trim() || "Maaden-Document";
    const fileName = clean.toLowerCase().endsWith(".pdf") ? clean : clean + ".pdf";
    const choice = await dialog.showMessageBox(win, {
      type: "question",
      title: "Maaden Steel Works — PDF / Print",
      message: `Export "${fileName}"`,
      detail: "Choose whether to save directly as a PDF file or send to a printer.",
      buttons: ["Save as PDF", "Print to Printer", "Cancel"],
      defaultId: 0,
      cancelId: 2,
    });
    if (choice.response === 2) return { ok: false, canceled: true };
    if (choice.response === 1) {
      win.webContents.print({ silent: false, printBackground: true });
      return { ok: true, printed: true };
    }
    const defaultPath = path.join(app.getPath("downloads"), fileName);
    const saveRes = await dialog.showSaveDialog(win, {
      title: "Save PDF",
      defaultPath,
      filters: [{ name: "PDF Document", extensions: ["pdf"] }],
    });
    if (saveRes.canceled || !saveRes.filePath) return { ok: false, canceled: true };
    try {
      const pdfBuf = await renderMaadenPDF(win);
      fs.writeFileSync(saveRes.filePath, pdfBuf);
      await shell.openPath(saveRes.filePath);
      return { ok: true, filePath: saveRes.filePath };
    } catch (err) {
      await dialog.showErrorBox("PDF Export Error", String(err && err.message ? err.message : err));
      return { ok: false, error: String(err) };
    }
  });

  ipcMain.handle("maaden-save-file", async (event, opts) => {
    const win = BrowserWindow.fromWebContents(event.sender) || mainWindow;
    if (!win) return { ok: false };
    const ext = String((opts && opts.ext) || "json").replace(/[^a-z0-9]/gi, "") || "json";
    const filterName = String((opts && opts.filterName) || "File");
    const clean =
      String((opts && opts.defaultName) || `maaden-export.${ext}`)
        .replace(/[\\/:*?"<>|]+/g, "-")
        .trim() || `maaden-export.${ext}`;
    const defaultPath = path.join(app.getPath("downloads"), clean);
    const saveRes = await dialog.showSaveDialog(win, {
      title: `Save ${filterName}`,
      defaultPath,
      filters: [{ name: filterName, extensions: [ext] }],
    });
    if (saveRes.canceled || !saveRes.filePath) return { ok: false, canceled: true };
    try {
      fs.writeFileSync(saveRes.filePath, String((opts && opts.content) || ""), "utf8");
      shell.showItemInFolder(saveRes.filePath);
      return { ok: true, filePath: saveRes.filePath };
    } catch (err) {
      await dialog.showErrorBox("Save File Error", String(err && err.message ? err.message : err));
      return { ok: false, error: String(err) };
    }
  });

  function execAsync(cmd, args, timeoutMs = 45000) {
    return new Promise((resolve, reject) => {
      execFile(cmd, args, { maxBuffer: 12 * 1024 * 1024, timeout: timeoutMs, windowsHide: true, encoding: "utf8" }, (err, stdout, stderr) => {
        if (err) reject(new Error(stderr || err.message));
        else resolve(String(stdout || "").trim());
      });
    });
  }

  function scanWithGemini(base64Data, mimeType, apiKey) {
    return new Promise((resolve, reject) => {
      const prompt =
        'Extract supplier invoice fields as pure JSON (no markdown) with keys: ' +
        '{"supplier":"","phone":"","no":"","date":"YYYY-MM-DD","type":"cash or credit",' +
        '"category":"Materials|Labour|Subcontract|Transport|Equipment & tools|Fuel|Site expenses|Office|Other",' +
        '"vat":0,"items":[{"t":"","u":"NOS","q":1,"r":0}],"total":0,"notes":""}. ' +
        'Normalize dates to YYYY-MM-DD, ensure q*r equals line amount, and handle Arabic/English handwritten text carefully.';
      const body = JSON.stringify({
        contents: [
          {
            parts: [
              { text: prompt },
              { inline_data: { mime_type: mimeType || "image/jpeg", data: base64Data } },
            ],
          },
        ],
        generationConfig: { temperature: 0.1, responseMimeType: "application/json" },
      });
      const req = https.request(
        `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(apiKey)}`,
        { method: "POST", headers: { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(body) }, timeout: 20000 },
        (res) => {
          let raw = "";
          res.on("data", (d) => (raw += d));
          res.on("end", () => {
            try {
              const j = JSON.parse(raw);
              const txt = j?.candidates?.[0]?.content?.parts?.[0]?.text || "";
              const clean = txt.replace(/^```json\s*|```$/gi, "").trim();
              resolve(JSON.parse(clean));
            } catch (e) {
              reject(e);
            }
          });
        }
      );
      req.on("error", reject);
      req.on("timeout", () => { req.destroy(new Error("AI request timeout")); });
      req.write(body);
      req.end();
    });
  }

  async function scanMacVision(filePath, isPdf) {
    const jxaPath = path.join(os.tmpdir(), `maaden_ocr_${process.pid}_${Date.now()}.jxa`);
    const jxaCode = `
ObjC.import('Foundation'); ObjC.import('AppKit'); ObjC.import('CoreImage'); ObjC.import('Vision'); ObjC.import('PDFKit');
function run(argv) {
  var fp = argv[0], isPdf = argv[1] === '1', ctx = $.CIContext.context, out = [], embeddedText = '';
  function ocrCG(cg) {
    var req = $.VNRecognizeTextRequest.alloc.initWithCompletionHandler(function(r) {
      var res = r.results, n = res ? res.count : 0;
      for (var i = 0; i < n; i++) {
        var o = res.objectAtIndex(i), cand = o.topCandidates(1);
        if (cand && cand.count > 0) {
          var b = o.boundingBox;
          out.push({ text: ObjC.unwrap(cand.objectAtIndex(0).string), x: +b.origin.x.toFixed(3), y: +b.origin.y.toFixed(3), w: +b.size.width.toFixed(3), h: +b.size.height.toFixed(3) });
        }
      }
    });
    req.recognitionLevel = 0; req.usesLanguageCorrection = false; req.recognitionLanguages = $(['en-US', 'ar-SA']);
    $.VNImageRequestHandler.alloc.initWithCGImageOptions(cg, $({})).performRequestsError($([req]), null);
  }
  function boostAndOcr(ci) {
    var ext = ci.extent, maxDim = Math.max(ext.size.width, ext.size.height);
    var sc = Math.max(1.0, 1800.0 / Math.max(1, maxDim));
    ci = ci.imageByApplyingTransform($.CGAffineTransformMakeScale(sc, sc));
    var f = $.CIFilter.filterWithName('CIColorControls');
    f.setValueForKey(ci, 'inputImage'); f.setValueForKey(1.35, 'inputContrast'); f.setValueForKey(0.0, 'inputSaturation');
    ci = f.outputImage || ci;
    var cg = ctx.createCGImageFromRect(ci, ci.extent);
    if (cg) ocrCG(cg);
  }
  if (isPdf) {
    var doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(fp));
    if (doc && doc.pageCount > 0) {
      var pg = doc.pageAtIndex(0);
      embeddedText = ObjC.unwrap(pg.string) || '';
      var nsImg = pg.thumbnailOfSizeForBox($.NSMakeSize(1800, 2400), 0);
      var tiff = nsImg ? nsImg.TIFFRepresentation : null;
      if (tiff) { var ci = $.CIImage.imageWithData(tiff); if (ci) boostAndOcr(ci); }
    }
  } else {
    var ci = $.CIImage.imageWithContentsOfURL($.NSURL.fileURLWithPath(fp));
    if (ci) boostAndOcr(ci);
  }
  return JSON.stringify({ lines: out, embeddedText: embeddedText });
}`;
    fs.writeFileSync(jxaPath, jxaCode, "utf8");
    try {
      const raw = await execAsync("/usr/bin/osascript", ["-l", "JavaScript", jxaPath, filePath, isPdf ? "1" : "0"]);
      return JSON.parse(raw || '{"lines":[]}');
    } finally {
      try { fs.unlinkSync(jxaPath); } catch (_) {}
    }
  }

  async function scanWinOcr(filePath, isPdf) {
    const psPath = path.join(os.tmpdir(), `maaden_ocr_${process.pid}_${Date.now()}.ps1`);
    const tick = "`";
    const psCode = `
param([string]$InputPath, [string]$IsPdf)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFolder, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.CreationCollisionOption, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.FileAccessMode, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapPixelFormat, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult, Windows.Media.Ocr, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and
  $_.GetParameters().Count -eq 1 -and
  $_.IsGenericMethodDefinition -and
  $_.GetGenericArguments().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation${tick}1'
})[0]
$asTaskAction = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and
  -not $_.IsGenericMethodDefinition -and
  $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
})[0]

function Await($WinRtTask, $ResultType) {
  $task = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
  $task.GetAwaiter().GetResult()
}

$workImg = $InputPath
$tmpImg = [System.IO.Path]::ChangeExtension([System.IO.Path]::GetTempFileName(), '.png')
try {
  if ($IsPdf -eq '1') {
    $null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType=WindowsRuntime]
    $sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($InputPath)) ([Windows.Storage.StorageFile])
    $pdf = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($sf)) ([Windows.Data.Pdf.PdfDocument])
    if ($pdf.PageCount -gt 0) {
      $pg = $pdf.GetPage(0)
      $fld = Await ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync([System.IO.Path]::GetDirectoryName($tmpImg))) ([Windows.Storage.StorageFolder])
      $outFile = Await ($fld.CreateFileAsync([System.IO.Path]::GetFileName($tmpImg), [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
      $stream = Await ($outFile.OpenAsync([Windows.Storage.FileAccessMode]::ReadWrite)) ([Windows.Storage.Streams.IRandomAccessStream])
      $t = $pg.RenderToStreamAsync($stream)
      $asTaskAction.Invoke($null, @($t)).GetAwaiter().GetResult()
      $stream.Dispose()
      $workImg = $tmpImg
    }
  } else {
    $bmp = [System.Drawing.Bitmap]::FromFile($InputPath)
    $maxD = [Math]::Max($bmp.Width, $bmp.Height)
    $sc = if ($maxD -lt 1600) { 1800.0 / [Math]::Max(1, $maxD) } elseif ($maxD -gt 2400) { 2200.0 / $maxD } else { 1.0 }
    $nw = [Math]::Max(1, [int]($bmp.Width * $sc))
    $nh = [Math]::Max(1, [int]($bmp.Height * $sc))
    $res = New-Object System.Drawing.Bitmap($nw, $nh, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($res)
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $ia = New-Object System.Drawing.Imaging.ImageAttributes
    $c = [float]1.25; $tr = [float](0.5 * (1.0 - $c))
    [float[][]]$mat = @(
      [float[]]((0.299 * $c), (0.299 * $c), (0.299 * $c), 0, 0),
      [float[]]((0.587 * $c), (0.587 * $c), (0.587 * $c), 0, 0),
      [float[]]((0.114 * $c), (0.114 * $c), (0.114 * $c), 0, 0),
      [float[]](0, 0, 0, 1, 0),
      [float[]]($tr, $tr, $tr, 0, 1)
    )
    $cm = New-Object System.Drawing.Imaging.ColorMatrix -ArgumentList (,$mat)
    $ia.SetColorMatrix($cm)
    $rect = New-Object System.Drawing.Rectangle(0, 0, $nw, $nh)
    $g.DrawImage($bmp, $rect, 0, 0, $bmp.Width, $bmp.Height, [System.Drawing.GraphicsUnit]::Pixel, $ia)
    $res.Save($tmpImg, [System.Drawing.Imaging.ImageFormat]::Png)
    $ia.Dispose(); $g.Dispose(); $res.Dispose(); $bmp.Dispose()
    $workImg = $tmpImg
  }
  $sf2 = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($workImg)) ([Windows.Storage.StorageFile])
  $stream2 = Await ($sf2.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream2)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $sb = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  if ($sb.BitmapPixelFormat -ne [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8 -and $sb.BitmapPixelFormat -ne [Windows.Graphics.Imaging.BitmapPixelFormat]::Gray8) {
    $sb2 = [Windows.Graphics.Imaging.SoftwareBitmap]::Convert($sb, [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8)
    $sb.Dispose(); $sb = $sb2
  }
  $w = [double]$sb.PixelWidth; $h = [double]$sb.PixelHeight
  $eng = $null
  try {
    $lang = [Windows.Globalization.Language]::new('en-US')
    if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($lang)) { $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang) }
  } catch {}
  if (-not $eng) { $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
  if (-not $eng) {
    $avail = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages
    if ($avail -and $avail.Count -gt 0) { $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($avail[0]) }
  }
  if (-not $eng) { throw 'No Windows OCR language pack installed. Install English/Arabic OCR in Windows Settings or enter an optional Gemini API key in Settings.' }
  $ocr = Await ($eng.RecognizeAsync($sb)) ([Windows.Media.Ocr.OcrResult])
  $lines = New-Object System.Collections.ArrayList
  foreach ($ln in $ocr.Lines) {
    $words = $ln.Words
    if ($words.Count -gt 0) {
      $minX = ($words | ForEach-Object { $_.BoundingRect.X } | Measure-Object -Minimum).Minimum
      $minY = ($words | ForEach-Object { $_.BoundingRect.Y } | Measure-Object -Minimum).Minimum
      $maxX = ($words | ForEach-Object { $_.BoundingRect.X + $_.BoundingRect.Width } | Measure-Object -Maximum).Maximum
      $maxY = ($words | ForEach-Object { $_.BoundingRect.Y + $_.BoundingRect.Height } | Measure-Object -Maximum).Maximum
      [void]$lines.Add(@{ text = [string]$ln.Text; x = [Math]::Round($minX/$w,3); y = [Math]::Round(1.0 - ($maxY/$h),3); w = [Math]::Round(($maxX-$minX)/$w,3); h = [Math]::Round(($maxY-$minY)/$h,3) })
    }
  }
  $sb.Dispose(); $stream2.Dispose()
  if ($lines.Count -eq 0 -and $workImg -ne $InputPath -and (Test-Path $InputPath)) {
    $sf3 = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($InputPath)) ([Windows.Storage.StorageFile])
    $st3 = Await ($sf3.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $dec3 = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st3)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $sb3 = Await ($dec3.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    if ($sb3.BitmapPixelFormat -ne [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8 -and $sb3.BitmapPixelFormat -ne [Windows.Graphics.Imaging.BitmapPixelFormat]::Gray8) {
      $sb4 = [Windows.Graphics.Imaging.SoftwareBitmap]::Convert($sb3, [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8)
      $sb3.Dispose(); $sb3 = $sb4
    }
    $w3 = [double]$sb3.PixelWidth; $h3 = [double]$sb3.PixelHeight
    $ocr3 = Await ($eng.RecognizeAsync($sb3)) ([Windows.Media.Ocr.OcrResult])
    foreach ($ln in $ocr3.Lines) {
      $words = $ln.Words
      if ($words.Count -gt 0) {
        $minX = ($words | ForEach-Object { $_.BoundingRect.X } | Measure-Object -Minimum).Minimum
        $minY = ($words | ForEach-Object { $_.BoundingRect.Y } | Measure-Object -Minimum).Minimum
        $maxX = ($words | ForEach-Object { $_.BoundingRect.X + $_.BoundingRect.Width } | Measure-Object -Maximum).Maximum
        $maxY = ($words | ForEach-Object { $_.BoundingRect.Y + $_.BoundingRect.Height } | Measure-Object -Maximum).Maximum
        [void]$lines.Add(@{ text = [string]$ln.Text; x = [Math]::Round($minX/$w3,3); y = [Math]::Round(1.0 - ($maxY/$h3),3); w = [Math]::Round(($maxX-$minX)/$w3,3); h = [Math]::Round(($maxY-$minY)/$h3,3) })
      }
    }
    $sb3.Dispose(); $st3.Dispose()
  }
  @{ lines = @($lines); embeddedText = '' } | ConvertTo-Json -Depth 4 -Compress
} finally {
  if (Test-Path $tmpImg) { Remove-Item $tmpImg -Force -ErrorAction SilentlyContinue }
}`;
    fs.writeFileSync(psPath, "\uFEFF" + psCode, "utf8");
    const sysPs = path.join(process.env.SystemRoot || "C:\\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
    const psExe = fs.existsSync(sysPs) ? sysPs : "powershell.exe";
    try {
      const raw = await execAsync(psExe, ["-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", psPath, filePath, isPdf ? "1" : "0"]);
      const idx = raw.lastIndexOf("{");
      const jsonStr = idx >= 0 ? raw.slice(idx) : raw;
      return JSON.parse(jsonStr || '{"lines":[]}');
    } finally {
      try { fs.unlinkSync(psPath); } catch (_) {}
    }
  }

  async function scanTesseractOffline(filePath) {
    const baseDir = __dirname.includes("app.asar") && !__dirname.includes("app.asar.unpacked")
      ? __dirname.replace("app.asar", "app.asar.unpacked")
      : __dirname;
    const tesseractPkg = path.join(baseDir, "node_modules", "tesseract.js");
    const { createWorker } = require(fs.existsSync(tesseractPkg) ? tesseractPkg : "tesseract.js");
    const workerPath = path.join(baseDir, "node_modules", "tesseract.js", "src", "worker-script", "node", "index.js");
    const corePath = path.join(baseDir, "node_modules", "tesseract.js-core");
    const langPath = path.join(baseDir, "tessdata");
    const imgSize = nativeImage.createFromPath(filePath).getSize();
    const imgW = Math.max(1, imgSize.width || 1000);
    const imgH = Math.max(1, imgSize.height || 1400);
    const worker = await createWorker(["eng", "ara"], 1, {
      ...(fs.existsSync(workerPath) ? { workerPath } : {}),
      ...(fs.existsSync(corePath) ? { corePath } : {}),
      ...(fs.existsSync(langPath) ? { langPath, gzip: true } : {}),
      cacheMethod: "none",
      errorHandler: () => {},
    });
    try {
      await worker.setParameters({ tessedit_pageseg_mode: "6", preserve_interword_spaces: "1" });
      const res = await worker.recognize(filePath, {}, { blocks: true });
      const data = (res && res.data) || {};
      const lines = [];
      for (const b of data.blocks || []) {
        for (const p of b.paragraphs || []) {
          for (const l of p.lines || []) {
            const bb = l.bbox || { x0: 0, y0: 0, x1: imgW, y1: 20 };
            const words = Array.isArray(l.words) ? l.words.filter((w) => String(w.text || "").replace(/\u200e|\u200f/g, "").trim()) : [];
            if (words.length > 1) {
              const lineH = Math.max(8, (bb.y1 || 20) - (bb.y0 || 0));
              const gapPx = Math.max(imgW * 0.025, lineH * 1.45);
              let grp = [words[0]];
              const flush = () => {
                const text = grp.map((w) => String(w.text || "").replace(/\u200e|\u200f/g, "").trim()).filter(Boolean).join(" ");
                if (!text) return;
                const x0 = Math.min(...grp.map((w) => (w.bbox ? w.bbox.x0 : bb.x0)));
                const y0 = Math.min(...grp.map((w) => (w.bbox ? w.bbox.y0 : bb.y0)));
                const x1 = Math.max(...grp.map((w) => (w.bbox ? w.bbox.x1 : bb.x1)));
                const y1 = Math.max(...grp.map((w) => (w.bbox ? w.bbox.y1 : bb.y1)));
                lines.push({
                  text,
                  x: +Math.max(0, Math.min(1, x0 / imgW)).toFixed(3),
                  y: +Math.max(0, Math.min(1, 1 - y1 / imgH)).toFixed(3),
                  w: +Math.max(0, Math.min(1, (x1 - x0) / imgW)).toFixed(3),
                  h: +Math.max(0, Math.min(1, (y1 - y0) / imgH)).toFixed(3),
                });
              };
              for (let wi = 1; wi < words.length; wi++) {
                const prev = grp[grp.length - 1];
                const curW = words[wi];
                const prevX1 = prev.bbox ? prev.bbox.x1 : 0;
                const curX0 = curW.bbox ? curW.bbox.x0 : 0;
                if (curX0 - prevX1 > gapPx) {
                  flush();
                  grp = [curW];
                } else {
                  grp.push(curW);
                }
              }
              flush();
            } else {
              const text = String(l.text || "").replace(/\u200e|\u200f/g, "").trim();
              if (!text) continue;
              lines.push({
                text,
                x: +Math.max(0, Math.min(1, bb.x0 / imgW)).toFixed(3),
                y: +Math.max(0, Math.min(1, 1 - bb.y1 / imgH)).toFixed(3),
                w: +Math.max(0, Math.min(1, (bb.x1 - bb.x0) / imgW)).toFixed(3),
                h: +Math.max(0, Math.min(1, (bb.y1 - bb.y0) / imgH)).toFixed(3),
              });
            }
          }
        }
      }
      return { lines, embeddedText: String(data.text || "").trim() };
    } finally {
      try { await worker.terminate(); } catch (_) {}
    }
  }

  async function renderWinPdfPng(filePath, outPng) {
    const psPath = path.join(os.tmpdir(), `maaden_pdf_${process.pid}_${Date.now()}.ps1`);
    const tick = "`";
    const psCode = `
param([string]$InputPath, [string]$OutPng)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFolder, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.CreationCollisionOption, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.FileAccessMode, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType=WindowsRuntime]
$asG = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethodDefinition -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation${tick}1' })[0]
$asA = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and -not $_.IsGenericMethodDefinition -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Aw($t,$tp){ $asG.MakeGenericMethod($tp).Invoke($null,@($t)).GetAwaiter().GetResult() }
$sf = Aw ([Windows.Storage.StorageFile]::GetFileFromPathAsync($InputPath)) ([Windows.Storage.StorageFile])
$pdf = Aw ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($sf)) ([Windows.Data.Pdf.PdfDocument])
if ($pdf.PageCount -gt 0) {
  $pg = $pdf.GetPage(0)
  $fld = Aw ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync([System.IO.Path]::GetDirectoryName($OutPng))) ([Windows.Storage.StorageFolder])
  $outF = Aw ($fld.CreateFileAsync([System.IO.Path]::GetFileName($OutPng), [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
  $st = Aw ($outF.OpenAsync([Windows.Storage.FileAccessMode]::ReadWrite)) ([Windows.Storage.Streams.IRandomAccessStream])
  $asA.Invoke($null,@($pg.RenderToStreamAsync($st))).GetAwaiter().GetResult()
  $st.Dispose()
}`;
    fs.writeFileSync(psPath, "\uFEFF" + psCode, "utf8");
    const sysPs = path.join(process.env.SystemRoot || "C:\\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
    const psExe = fs.existsSync(sysPs) ? sysPs : "powershell.exe";
    try {
      await execAsync(psExe, ["-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", psPath, filePath, outPng]);
      return fs.existsSync(outPng);
    } finally {
      try { fs.unlinkSync(psPath); } catch (_) {}
    }
  }

  ipcMain.handle("maaden-scan-invoice", async (_event, opts) => {
    const dataUrl = String((opts && opts.dataUrl) || "");
    const fileName = String((opts && opts.fileName) || "invoice.jpg");
    const mime = String((opts && opts.mime) || (/\.pdf$/i.test(fileName) ? "application/pdf" : "image/jpeg"));
    const aiKey = String((opts && opts.aiKey) || "").trim();
    const m = /^data:([^;]+);base64,(.*)$/s.exec(dataUrl);
    if (!m) return { ok: false, error: "Invalid image/PDF data" };
    const mimeType = String(m[1] || mime || "").toLowerCase();
    const ext = /pdf/i.test(mimeType) ? ".pdf" : /png/i.test(mimeType) ? ".png" : /webp/i.test(mimeType) ? ".webp" : /bmp/i.test(mimeType) ? ".bmp" : ".jpg";
    const isPdf = ext === ".pdf";
    const tmpFile = path.join(os.tmpdir(), `maaden_scan_${process.pid}_${Date.now()}${ext}`);
    const tmpPdfPng = path.join(os.tmpdir(), `maaden_pdf_${process.pid}_${Date.now()}.png`);
    const scoreOut = (o) => {
      const ls = Array.isArray(o && o.lines) ? o.lines : [];
      const numLs = ls.filter((l) => /\d/.test(String((l && l.text) || ""))).length;
      return ls.length + numLs * 3;
    };
    try {
      fs.writeFileSync(tmpFile, Buffer.from(m[2], "base64"));
      if (aiKey) {
        try {
          const ai = await scanWithGemini(m[2], m[1] || mime, aiKey);
          if (ai && typeof ai === "object") {
            return { ok: true, engine: "AI Vision", ai, lines: [], rawText: "" };
          }
        } catch (_) {
          // Online AI unavailable or failed: fall back automatically to free offline OCR
        }
      }
      let out = { lines: [], embeddedText: "" };
      let engine = "Built-in Offline OCR";
      let osErr = "";
      if (process.platform === "darwin") {
        engine = "macOS Offline OCR";
        try { out = await scanMacVision(tmpFile, isPdf); } catch (e) { osErr = String(e && e.message ? e.message : e); }
        const numLs = (out.lines || []).filter((l) => /\d/.test(String(l.text || ""))).length;
        if ((!out.lines || out.lines.length < 6 || numLs < 2) && !isPdf) {
          try {
            const tOut = await scanTesseractOffline(tmpFile);
            if (scoreOut(tOut) > scoreOut(out)) {
              out = tOut; engine = "Built-in Offline OCR";
            }
          } catch (_) {}
        }
      } else if (process.platform === "win32") {
        engine = "Windows Offline OCR";
        try { out = await scanWinOcr(tmpFile, isPdf); } catch (e) { osErr = String(e && e.message ? e.message : e); }
        const numLs = (out.lines || []).filter((l) => /\d/.test(String(l.text || ""))).length;
        if (!out.lines || out.lines.length < 8 || numLs < 3) {
          let tessTarget = tmpFile;
          if (isPdf) {
            try {
              if (await renderWinPdfPng(tmpFile, tmpPdfPng)) tessTarget = tmpPdfPng;
            } catch (_) {}
          }
          if (!isPdf || tessTarget === tmpPdfPng) {
            try {
              const tOut = await scanTesseractOffline(tessTarget);
              if (scoreOut(tOut) >= scoreOut(out)) {
                out = tOut; engine = "Built-in Offline OCR";
              }
            } catch (e2) {
              if (osErr && (!out.lines || !out.lines.length)) throw new Error(`${osErr} | Fallback: ${e2 && e2.message ? e2.message : e2}`);
            }
          } else if (osErr && (!out.lines || !out.lines.length)) {
            throw new Error(osErr);
          }
        }
      } else {
        if (!isPdf) out = await scanTesseractOffline(tmpFile);
        else return { ok: false, error: "PDF OCR requires macOS or Windows desktop app" };
      }
      const lines = Array.isArray(out.lines) ? out.lines : [];
      const rawText = [out.embeddedText || "", lines.map((l) => l.text).join("\n")].filter(Boolean).join("\n");
      return { ok: true, engine, lines, rawText };
    } catch (err) {
      return { ok: false, error: String(err && err.message ? err.message : err) };
    } finally {
      try { fs.unlinkSync(tmpFile); } catch (_) {}
      try { fs.unlinkSync(tmpPdfPng); } catch (_) {}
    }
  });

  function setupMenu() {
    if (process.platform === "darwin") {
      const tpl = [
        {
          label: "Maaden Steel Works",
          submenu: [{ role: "about" }, { type: "separator" }, { role: "hide" }, { role: "hideOthers" }, { type: "separator" }, { role: "quit" }],
        },
        {
          label: "Edit",
          submenu: [{ role: "undo" }, { role: "redo" }, { type: "separator" }, { role: "cut" }, { role: "copy" }, { role: "paste" }, { role: "selectAll" }],
        },
        {
          label: "Window",
          submenu: [{ role: "minimize" }, { role: "zoom" }, { role: "close" }],
        },
      ];
      Menu.setApplicationMenu(Menu.buildFromTemplate(tpl));
    } else {
      Menu.setApplicationMenu(null);
    }
  }

  function createWindow() {
    setupMenu();
    const isPdfTest = Boolean(process.env.MAADEN_TEST_PDF_OUT);
    mainWindow = new BrowserWindow({
      show: !isPdfTest,
      width: 1366,
      height: 860,
      minWidth: 1000,
      minHeight: 640,
      title: "Maaden Steel Works",
      icon: path.join(__dirname, "icons", process.platform === "win32" ? "icon.ico" : "icon.png"),
      autoHideMenuBar: true,
      backgroundColor: "#f0f4fa",
      webPreferences: {
        preload: path.join(__dirname, "preload.js"),
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        devTools: false,
      },
    });
    mainWindow.setMenuBarVisibility(false);
    if (!isPdfTest) mainWindow.maximize();
    mainWindow.on("page-title-updated", (e) => e.preventDefault());
    mainWindow.webContents.on("will-navigate", (e, url) => {
      if (!url.startsWith("file:")) e.preventDefault();
    });
    mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
    mainWindow.webContents.on("did-fail-load", (_e, code, desc, url) => {
      if (!isPdfTest) dialog.showErrorBox("Maaden Steel Works — Load Error", `Failed to load (${code}): ${desc}\n${url}`);
    });
    mainWindow.webContents.on("render-process-gone", (_e, details) => {
      if (!isPdfTest) dialog.showErrorBox("Maaden Steel Works — Window Error", `Renderer stopped (${details && details.reason}). Please restart the app.`);
    });
    mainWindow.loadFile(path.join(__dirname, "index.html"));
    if (isPdfTest) {
      mainWindow.webContents.once("did-finish-load", async () => {
        try {
          await mainWindow.webContents.executeJavaScript(`
            (() => {
              window.__maadenSavePDF = null;
              window.print = () => {};
              db.quotes.push({
                id: 1, ref: 'MQS-TEST-01', date: '2026-12-02', client: 'Al Wakra Trading W.L.L.',
                project: 'Steel Warehouse', loc: 'Doha', subject: 'Steel Works',
                title: 'Proposal Offer', currency: 'Q.R.', vat: 0, disc: 500, discNote: 'Special Discount',
                items: [{ t: 'HEB 200 Steel Beams', desc: 'Fabrication and installation', u: 'TON', q: 10, r: 4500 }],
                status: 'Draft'
              });
              pdf(1);
            })()
          `);
          await new Promise((r) => setTimeout(r, 400));
          const buf = await renderMaadenPDF(mainWindow);
          fs.writeFileSync(process.env.MAADEN_TEST_PDF_OUT, buf);
          console.log("MAADEN_TEST_PDF_OUT_OK", buf.length);
          app.exit(0);
        } catch (err) {
          console.error("MAADEN_TEST_PDF_OUT_ERR", err);
          app.exit(1);
        }
      });
    }
  }

  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    if (process.env.MAADEN_TEST_TESS_IMG) {
      try {
        const res = await scanTesseractOffline(process.env.MAADEN_TEST_TESS_IMG);
        console.log("MAADEN_TEST_TESS_OK", (res.lines || []).length, JSON.stringify((res.lines || []).slice(0, 4).map((l) => l.text)));
        app.exit(0);
      } catch (err) {
        console.error("MAADEN_TEST_TESS_ERR", err);
        app.exit(1);
      }
      return;
    }
    createWindow();
    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });

  app.on("window-all-closed", () => {
    app.quit();
  });
}
