const { app, BrowserWindow, Menu, ipcMain, dialog, shell } = require("electron");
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
    const footSvg = art.foot.replace("<svg ", '<svg style="width:100%;height:34mm;display:block;position:absolute;left:0;bottom:0" ');
    const headerTemplate = `<div style="width:100%;height:35mm;margin:0;padding:0;background:transparent;-webkit-print-color-adjust:exact;print-color-adjust:exact">${headSvg}</div>`;
    const footerTemplate = `<div style="width:100%;height:36mm;margin:0;padding:0;position:relative;background:transparent;font-family:Arial,Helvetica,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact"><div style="position:absolute;top:0.5mm;right:14mm;font-size:9pt;font-weight:700;color:#1b4a8a;z-index:2">Page | <span class="pageNumber"></span> of <span class="totalPages"></span></div>${footSvg}</div>`;
    win.setBackgroundColor("#ffffff");
    try {
      return await win.webContents.printToPDF({
        printBackground: true,
        pageSize: "A4",
        preferCSSPageSize: false,
        margins: { top: 42 / 25.4, bottom: 38 / 25.4, left: 0, right: 0 },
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

  ipcMain.handle("maaden-scan-invoice", async (_event, opts) => {
    const dataUrl = String((opts && opts.dataUrl) || "");
    const fileName = String((opts && opts.fileName) || "invoice.jpg");
    const mime = String((opts && opts.mime) || (/\.pdf$/i.test(fileName) ? "application/pdf" : "image/jpeg"));
    const aiKey = String((opts && opts.aiKey) || "").trim();
    const m = /^data:([^;]+);base64,(.*)$/s.exec(dataUrl);
    if (!m) return { ok: false, error: "Invalid image/PDF data" };
    const ext = path.extname(fileName) || (/pdf/i.test(m[1]) ? ".pdf" : ".jpg");
    const isPdf = /\.pdf$/i.test(ext) || /pdf/i.test(mime);
    const tmpFile = path.join(os.tmpdir(), `maaden_scan_${process.pid}_${Date.now()}${ext}`);
    try {
      fs.writeFileSync(tmpFile, Buffer.from(m[2], "base64"));
      if (aiKey) {
        try {
          const ai = await scanWithGemini(m[2], m[1] || mime, aiKey);
          if (ai && typeof ai === "object") {
            return { ok: true, engine: "AI Vision", ai, lines: [], rawText: "" };
          }
        } catch (_) {
          // Online AI unavailable or failed: fall back automatically to free offline OS OCR
        }
      }
      let out = { lines: [], embeddedText: "" };
      if (process.platform === "darwin") out = await scanMacVision(tmpFile, isPdf);
      else if (process.platform === "win32") out = await scanWinOcr(tmpFile, isPdf);
      else return { ok: false, error: "Offline OCR requires macOS or Windows desktop app" };
      const lines = Array.isArray(out.lines) ? out.lines : [];
      const rawText = [out.embeddedText || "", lines.map((l) => l.text).join("\n")].filter(Boolean).join("\n");
      return {
        ok: true,
        engine: process.platform === "darwin" ? "macOS Offline OCR" : "Windows Offline OCR",
        lines,
        rawText,
      };
    } catch (err) {
      return { ok: false, error: String(err && err.message ? err.message : err) };
    } finally {
      try { fs.unlinkSync(tmpFile); } catch (_) {}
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

  app.whenReady().then(() => {
    createWindow();
    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });

  app.on("window-all-closed", () => {
    app.quit();
  });
}
