const { app, BrowserWindow, Menu } = require("electron");
const path = require("path");

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  let mainWindow = null;

  function createWindow() {
    Menu.setApplicationMenu(null);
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
