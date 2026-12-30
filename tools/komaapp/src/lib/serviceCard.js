// Also inlined in the standalone Koma Setup page. test_e2e_flasher checks parity.
// Capture the complete visible setup card. Re-enumerate before each write and
// check the target again before unlinking. The browser has no atomic compare-and-delete.
export async function serviceCard(dir, hash, shooting = false) {
  const refuse = message => { throw Object.assign(new Error(message), {stage: 'card', why: 'unsafe', detail: message}); };
  const changed = 'The setup card changed. Keep it out of the camera and inspect it again.';
  const read = async (root, name) => {
    const file = await (await root.getFileHandle(name)).getFile();
    if (file.size > (name === 'QRFLECT3' ? 2202472 : 65556)) refuse('Unexpected file size for ' + name + '. Set this card aside.');
    return new Uint8Array(await file.arrayBuffer());
  };
  const scan = async () => {
    const files = new Map(), folders = [], names = new Set();
    for await (const [name, entry] of dir.entries()) {
      if (name.startsWith('.')) continue;
      if (names.has(name.toUpperCase())) refuse('Duplicate file names. Use a clean setup card.');
      names.add(name.toUpperCase());
      if (name.toUpperCase() === 'DCIM' && entry.kind === 'directory') {
        folders.push(name);
        if (shooting) continue;
        for await (const [sub, child] of entry.entries()) {
          if (child.kind !== 'directory' || !/^\d{3}RICOH$/i.test(sub)) refuse('Use an empty setup card without photos.');
          for await (const _ of child.entries()) refuse('Use an empty setup card without photos.');
          folders.push(name + '/' + sub);
        }
      } else {
        if (entry.kind !== 'file' || !/^(QRFLECT3|GRMOD\.BIN|KOMA(PKG|BAK)\.BIN|IROMINST\.TXT|KOMA(ID|RM|LOG|DIAG|TRC|TIME|BATT)\.TXT|PARAM\.(CUR|OK|BAD|SAV))$/.test(name))
          refuse('Unexpected file or folder ' + name + '. Use a clean setup card.');
        const bytes = await read(dir, name);
        files.set(name, {bytes, sha: await hash(bytes)});
      }
    }
    if (!folders.length) refuse('Choose the SD card itself, one level above DCIM.');
    return {files, folders: JSON.stringify(folders.sort())};
  };
  const {files, folders} = await scan();
  const verify = async () => {
    const now = await scan();
    if (now.folders !== folders || now.files.size !== files.size) refuse(changed);
    for (const [name, f] of files) if (now.files.get(name)?.sha !== f.sha) refuse(changed);
  };
  const remove = async name => {
    if (!files.has(name)) return;
    await verify();
    if (await hash(await read(dir, name)) !== files.get(name).sha) refuse(changed);
    await dir.removeEntry(name);
    files.delete(name);
  };
  const add = async (name, bytes) => {
    await verify();
    if (files.has(name)) refuse(changed);
    try {
      await dir.getFileHandle(name);
      refuse(changed);
    } catch (e) { if (e.name !== 'NotFoundError') throw e; }
    const writer = await (await dir.getFileHandle(name, {create: true})).createWritable();
    try { await writer.write(bytes); await writer.close(); }
    catch (e) { await writer.abort().catch(() => {}); throw e; }
    const sha = await hash(bytes);
    if (await hash(await read(dir, name)) !== sha) refuse(changed);
    files.set(name, {bytes, sha});
  };
  return {files, verify, remove, add, refuse};
}
