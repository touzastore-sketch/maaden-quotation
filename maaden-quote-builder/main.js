const { app, BrowserWindow, Menu, ipcMain } = require("electron");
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
        event.returnValue = result;
      }
    });
    pWin.loadURL("data:text/html;charset=utf-8," + encodeURIComponent(buildPromptHtml(arg.message, arg.defaultValue)));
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
    mainWindow = new BrowserWindow({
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
    mainWindow.maximize();
    mainWindow.on("page-title-updated", (e) => e.preventDefault());
    mainWindow.webContents.on("will-navigate", (e, url) => {
      if (!url.startsWith("file:")) e.preventDefault();
    });
    mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
    mainWindow.loadFile(path.join(__dirname, "index.html"));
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
