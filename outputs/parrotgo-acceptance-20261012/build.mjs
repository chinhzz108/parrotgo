import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';

const out = path.dirname(new URL(import.meta.url).pathname).replace(/^\/([A-Za-z]:)/,'$1');
const root = path.resolve(out, '../..');
const runDir = path.join(root,'reports/acceptance/8d223d96944d413fb6bfb19ba1c1b7b1');
const run = JSON.parse(await fs.readFile(path.join(runDir,'run.json'),'utf8'));
const images = JSON.parse(await fs.readFile(path.join(runDir,'render-manifest.json'),'utf8'));
const wb = Workbook.create();
const sheets = Object.fromEntries(['Tong quan','5 ca test','16 kich ban','Transcript','Anh'].map(name=>[name,wb.worksheets.add(name)]));
const turns = [];
for(const [id,c] of Object.entries(run.cases)) {
  let i=0;
  for(const e of c.events) if(e.type==='cli_turn') turns.push({id,turn:++i,...e.data});
}
const status = s=>s==='RUNNING'?'Chờ đánh giá':s==='BLOCKED'?'Chưa kiểm chứng':s;
function base(sheet,title,subtitle,headers,rows,widths,heights=100) {
  const last=String.fromCharCode(64+headers.length), end=rows.length+5;
  sheet.showGridLines=false;
  sheet.getRange(`A1:${last}${end}`).format.font={name:'Arial',size:11,color:'#223247'};
  sheet.getRange('A1').format.rowHeight=32;sheet.getRange('A1').values=[[title]];sheet.getRange('A1').format.font={name:'Arial',size:18,bold:true};
  sheet.getRange(`A2:${last}3`).merge();sheet.getRange('A2').values=[[subtitle]];
  sheet.getRange(`A2:${last}3`).format.wrapText=true;
  sheet.getRange('A5').write([headers,...rows]);
  sheet.getRange(`A5:${last}5`).format={fill:'#243B53',font:{name:'Arial',size:11,bold:true,color:'#FFFFFF'},rowHeight:32,wrapText:true};
  if(rows.length) {
    sheet.getRange(`A6:${last}${end}`).format.wrapText=true;
    sheet.getRange(`A6:${last}${end}`).format.verticalAlignment='top';
    sheet.getRange(`A6:${last}${end}`).format.rowHeight=heights;
    for(let i=0;i<rows.length;i++) if(i%2===0)sheet.getRange(`A${i+6}:${last}${i+6}`).format.fill='#F2F5F8';
    sheet.tables.add(`A5:${last}${end}`,true,title.startsWith('5')?'ManualCases':title.startsWith('16')?'VoiceCases':title==='Transcript'?'TranscriptTable':'Overview');
  }
  widths.forEach((w,i)=>sheet.getRange(`${String.fromCharCode(65+i)}:${String.fromCharCode(65+i)}`).format.columnWidth=w);
  sheet.freezePanes.freezeRows(5);
}
const firstImage = id=>images.findIndex(i=>i.case_id===id);
const imageCell = i=>`${['A','B','C'][i%3]}${5+Math.floor(i/3)*19}`;
for(const suite of ['manual','voice']) {
  const entries=Object.entries(run.cases).filter(([id,c])=>c.definition.suite===suite);
  const rows=entries.map(([id,c])=>{
    const ts=turns.filter(t=>t.id===id),last=ts.at(-1),st=last?.booking_state||{};
    const db=c.events.findLast(e=>e.type==='database_snapshot')?.data;
    const observation=`Trạng thái cuối: ${st.booking_status||'chưa có'}. Số đơn: ${db?.booking_count??'chưa đối chiếu'}.\nBot: ${last?.bot_response||'chưa có phản hồi'}`;
    return [id,c.definition.title,c.definition.turns.map((t,i)=>`${i+1}. ${t}`).join('\n'),c.definition.expected,observation,ts.length,status(c.status),c.actual||'',null];
  });
  const name=suite==='manual'?'5 ca test':'16 kich ban';
  const sheet=sheets[name];
  base(sheet,name,'Nguồn: run.json. Kết quả CLI thật; chưa kết luận Pass/Fail. Ảnh dựng bằng HTML/CSS của web.',['Mã','Nội dung','Câu mẫu / bước','Mong đợi','Quan sát thực tế','Số lượt','Trạng thái','Đánh giá / ghi chú','Ảnh'],rows,[9,36,58,48,64,10,21,42,16],180);
  entries.forEach(([id,c],i)=>{
    const pos=firstImage(id);if(pos>=0)sheet.getRange(`I${i+6}`).values=[[`Anh!${imageCell(pos)}`]];
  });
  sheet.getRange(`F6:F${rows.length+5}`).setNumberFormat('0');
  sheet.getRange(`H6:H${rows.length+5}`).format.fill='#FFF4D6';
  sheet.getRange(`G6:G${rows.length+5}`).dataValidation={rule:{type:'list',values:['Chờ đánh giá','PASS','FAIL','Chưa kiểm chứng']}};
}
const transcriptRows=turns.map(t=>[t.id,t.turn,t.user_message,t.bot_response,t.booking_state?.booking_status||'',t.elapsed_ms,null]);
base(sheets.Transcript,'Transcript','51 lượt nhập văn bản. Thời gian là xử lý CLI (ms), không phải độ trễ âm thanh đầu-cuối.',['Mã ca','Lượt','Khách nói','Bot trả lời','Trạng thái cuối lượt','Thời gian (ms)','Ảnh'],transcriptRows,[10,8,65,88,22,17,14],125);
turns.forEach((t,i)=>{const pos=images.findIndex(im=>im.case_id===t.id&&im.turn===t.turn);if(pos>=0)sheets.Transcript.getRange(`G${i+6}`).values=[[`Anh!${imageCell(pos)}`]];});
sheets.Transcript.getRange(`F6:F${turns.length+5}`).setNumberFormat('#,##0.0');
sheets.Transcript.getRange(`B6:B${turns.length+5}`).setNumberFormat('0');
const summary=sheets['Tong quan'];
base(summary,'Kết quả kiểm thử ParrotGo','Ngày chạy 12/10/2026. Cerebras qwen-3.8-27b; thinking tắt. Đẩy câu mẫu qua CLI, chưa kiểm thử micro/STT/TTS.',['Chỉ tiêu','Giá trị','Diễn giải'],[
 ['Ca manual',null,'M01–M05'],['Kịch bản thoại',null,'V01–V16: chỉ chạy phần văn bản'],['Lượt hội thoại',null,'Nguyên văn khách/bot trong Transcript'],['Ảnh PNG',images.filter(i=>i.png).length,'Ảnh nhúng trong sheet Anh'],['Chờ đánh giá',null,'Đã chạy, có bằng chứng, chưa kết luận đạt'],['Chưa kiểm chứng',null,'V15/V16: phần im lặng, micro và loa'],['Đạt',null,'Chỉ tăng khi người đánh giá chọn PASS'],['Không đạt',null,'Chỉ tăng khi người đánh giá chọn FAIL'],['Nguồn','run.json; render-manifest.json','Đợt '+run.id],['Phạm vi','CLI văn bản','Header ảnh ghi CLI replay; ảnh không chứng minh cuộc gọi thật'],['Lỗi quan sát','Xác nhận / làm rõ địa chỉ','Có câu xác nhận bị ghép vào địa chỉ và câu hỏi làm rõ lặp lại; xem transcript.']
],[28,43,88],45);
const formulas={6:"=COUNTA('5 ca test'!A6:A10)",7:"=COUNTA('16 kich ban'!A6:A21)",8:"=COUNTA('Transcript'!A6:A56)",10:`=COUNTIF('5 ca test'!G6:G10,"Chờ đánh giá")+COUNTIF('16 kich ban'!G6:G21,"Chờ đánh giá")`,11:`=COUNTIF('5 ca test'!G6:G10,"Chưa kiểm chứng")+COUNTIF('16 kich ban'!G6:G21,"Chưa kiểm chứng")`,12:`=COUNTIF('5 ca test'!G6:G10,"PASS")+COUNTIF('16 kich ban'!G6:G21,"PASS")`,13:`=COUNTIF('5 ca test'!G6:G10,"FAIL")+COUNTIF('16 kich ban'!G6:G21,"FAIL")`};
for(const [row,f]of Object.entries(formulas))summary.getRange(`B${row}`).formulas=[[f]];
const gallery=sheets.Anh;gallery.showGridLines=false;
gallery.getRange('A1:C328').format.font={name:'Arial',size:11,color:'#223247'};
gallery.getRange('A:C').format.columnWidth=36;
gallery.getRange('A1').format.rowHeight=32;gallery.getRange('A1').values=[['Ảnh từ kết quả CLI']];gallery.getRange('A1').format.font={name:'Arial',size:18,bold:true};
gallery.getRange('A2:C3').merge();gallery.getRange('A2').values=[['51 ảnh dùng giao diện HTML/CSS của web, điền transcript CLI. Các nút trong ảnh không phải một cuộc gọi thật.']];gallery.getRange('A2:C3').format.wrapText=true;
gallery.getRange('A4:C328').format.rowHeight=20;
for(let i=0;i<images.length;i++) {
 const im=images[i],r=5+Math.floor(i/3)*19,c=i%3;
 gallery.getCell(r-1,c).values=[[`${im.case_id} · Lượt ${im.turn}`]];
 gallery.getCell(r-1,c).format.font={name:'Arial',size:11,bold:true};
 if(im.png){const bytes=await fs.readFile(path.join(runDir,im.png));gallery.images.add({dataUrl:'data:image/png;base64,'+bytes.toString('base64'),anchor:{from:{row:r,col:c},extent:{widthPx:245,heightPx:354}}});}
}
console.log((await wb.inspect({kind:'table',range:"'Tong quan'!A5:C13",include:'values,formulas',tableMaxRows:9,tableMaxCols:3,maxChars:2400})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:30},summary:'formula errors',maxChars:1200})).ndjson);
for(const [name,range] of [['Tong quan','A1:C13'],['5 ca test','A1:I7'],['16 kich ban','A1:I7'],['Transcript','A1:G7'],['Anh','A1:C23']]){
 const preview=await wb.render({sheetName:name,range,scale:1,format:'png'});
 await fs.writeFile(path.join(out,`${name.replaceAll(' ','-')}.png`),new Uint8Array(await preview.arrayBuffer()));
}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(path.join(out,'ParrotGo_Ket_qua_21_ca.xlsx'));
console.log('Exported workbook with 21 cases, 51 turns, 51 embedded images.');
