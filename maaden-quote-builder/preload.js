const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("__maadenPrompt", (message, defaultValue) =>
  ipcRenderer.sendSync("maaden-prompt", {
    message: String(message || ""),
    defaultValue: String(defaultValue ?? ""),
  })
);

contextBridge.exposeInMainWorld("__maadenSavePDF", (suggestedName) =>
  ipcRenderer.invoke("maaden-save-pdf", String(suggestedName || "Maaden-Document"))
);
