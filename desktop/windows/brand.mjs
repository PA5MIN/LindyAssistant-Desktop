import fs from 'node:fs';
import * as PE from 'pe-library';
import {Data,Resource} from 'resedit';

const [, , file, pngFile, version] = process.argv;
const png = fs.readFileSync(pngFile);
if (png.readUInt32BE(16) !== 256 || png.readUInt32BE(20) !== 256) throw Error('Expected a 256px icon');
const header = Buffer.alloc(22);
header.writeUInt16LE(1,2);
header.writeUInt16LE(1,4);
header.writeUInt16LE(1,10);
header.writeUInt16LE(32,12);
header.writeUInt32LE(png.length,14);
header.writeUInt32LE(22,18);
const icons = Data.IconFile.from(Buffer.concat([header,png])).icons.map(i => i.data);
const exe = PE.NtExecutable.from(fs.readFileSync(file),{ignoreCert:true});
const resources = PE.NtExecutableResource.from(exe);
const groups = Resource.IconGroupEntry.fromEntries(resources.entries);
if (!groups.length) throw Error('Missing app icon');
for (const group of groups) {
  Resource.IconGroupEntry.replaceIconsForResource(resources.entries,group.id,group.lang,icons);
}
const [info] = Resource.VersionInfo.fromEntries(resources.entries);
for (const lang of info.getAllLanguagesForStringValues()) {
  info.setFileVersion(version,lang.lang);
  info.setProductVersion(version,lang.lang);
  info.setStringValues(lang,{FileDescription:'Lindy Desktop', ProductName:'Lindy',
    CompanyName:'Lindy Assistant',OriginalFilename:'Lindy.exe',InternalName:'Lindy'});
}
info.outputToResourceEntries(resources.entries);
resources.outputResource(exe);
fs.writeFileSync(file,Buffer.from(exe.generate()));
