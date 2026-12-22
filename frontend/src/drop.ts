export type DroppedFile = { file: File; relPath: string }

async function walk(entry: any, out: DroppedFile[]): Promise<void> {
  if (entry.isFile) {
    await new Promise<void>(resolve => entry.file((file: File) => {
      out.push({ file, relPath: String(entry.fullPath || file.name).replace(/^\//, '') })
      resolve()
    }, () => resolve()))
  } else if (entry.isDirectory) {
    const reader = entry.createReader()
    let batch: any[]
    // readEntries returns a folder in chunks; an empty chunk means the end.
    do {
      batch = await new Promise<any[]>(resolve => reader.readEntries(resolve, () => resolve([])))
      for (const child of batch) await walk(child, out)
    } while (batch.length > 0)
  }
}

/** Every file in a drop, including those inside folders. Call it before any await in the drop handler. */
export async function droppedFiles(dt: DataTransfer): Promise<DroppedFile[]> {
  const entries = Array.from(dt.items || []).map(item => (item as any).webkitGetAsEntry?.()).filter(Boolean)
  if (!entries.length) return Array.from(dt.files || []).map(file => ({ file, relPath: file.name }))
  const out: DroppedFile[] = []
  for (const entry of entries) await walk(entry, out)
  return out.filter(({ file }) => !/^(\.DS_Store|Thumbs\.db|desktop\.ini)$|^(\._|~\$)/.test(file.name))
}
