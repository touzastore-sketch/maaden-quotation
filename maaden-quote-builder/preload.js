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

contextBridge.exposeInMainWorld("__maadenSaveFile", (opts) =>
  ipcRenderer.invoke("maaden-save-file", {
    defaultName: String((opts && opts.defaultName) || "maaden-backup.json"),
    content: String((opts && opts.content) || ""),
    filterName: String((opts && opts.filterName) || "JSON Backup"),
    ext: String((opts && opts.ext) || "json"),
  })
);
