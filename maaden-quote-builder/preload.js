const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("__maadenAlert", (message) =>
  ipcRenderer.sendSync("maaden-alert", String(message || ""))
);

contextBridge.exposeInMainWorld("__maadenConfirm", (message) =>
  ipcRenderer.sendSync("maaden-confirm", String(message || ""))
);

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

contextBridge.exposeInMainWorld("__maadenScanInvoice", (opts) =>
  ipcRenderer.invoke("maaden-scan-invoice", {
    dataUrl: String((opts && opts.dataUrl) || ""),
    fileName: String((opts && opts.fileName) || "invoice.jpg"),
    mime: String((opts && opts.mime) || "image/jpeg"),
    aiKey: String((opts && opts.aiKey) || ""),
  })
);
