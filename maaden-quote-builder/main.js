const { app, BrowserWindow, Menu, ipcMain, dialog, shell } = require("electron");
const fs = require("fs");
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
