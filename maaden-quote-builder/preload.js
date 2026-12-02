const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("__maadenPrompt", (message, defaultValue) =>
  ipcRenderer.sendSync("maaden-prompt", {
    message: String(message || ""),
    defaultValue: String(defaultValue ?? ""),
  })
);
