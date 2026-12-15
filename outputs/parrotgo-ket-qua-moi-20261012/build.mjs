import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';

const out = path.dirname(fileURLToPath(import.meta.url));
const runId = '9216cd1555bc4176a212f782ea0a66a5';
const runDir = path.resolve(out, '../../reports/acceptance', runId);
const run = JSON.parse(await fs.readFile(path.join(runDir, 'run.json'), 'utf8'));
const verification = JSON.parse(await fs.readFile(path.join(runDir, 'booking-verification.json'), 'utf8'));
const manifest = JSON.parse(await fs.readFile(path.join(runDir, 'render-manifest.json'), 'utf8'));
const pictures = await Promise.all(manifest.map(async im => {
  const bytes = await fs.readFile(path.join(runDir, im.png));
  return {...im, bytes, width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20)};
}));
const imageWidth = 245;
const stride = Math.ceil(Math.max(...pictures.map(im => im.height * imageWidth / im.width)) / (20 * 4 / 3)) + 2;
const imageCell = i => `${['A','B','C'][i % 3]}${5 + Math.floor(i / 3) * stride}`;
const wb = Workbook.create();
const sheets = Object.fromEntries(['Tong quan', '5 ca manual', '16 kich ban', 'Transcript', 'Hoi dap', 'Anh'].map(n => [n, wb.worksheets.add(n)]));
const turns = [];
for (const [id, c] of Object.entries(run.cases)) {
  let turn = 0;
  for (const e of c.events) if (e.type === 'cli_turn') turns.push({id, turn: ++turn, ...e.data});
}
const verified = Object.fromEntries(verification.results.map(r => [r.case_id, r]));

function base(sheet, title, subtitle, headers, rows, widths, tableName, rowHeight = 100) {
  const last = String.fromCharCode(64 + headers.length), end = rows.length + 5;
  sheet.showGridLines = false;
  sheet.getRange(`A1:${last}${end}`).format.font = {name:'Arial',size:11,color:'#223247'};
  sheet.getRange('A1').values = [[title]];
  sheet.getRange('A1').format.font = {name:'Arial',size:18,bold:true};
  sheet.getRange('A1').format.rowHeight = 32;
  sheet.getRange(`A2:${last}3`).merge();
  sheet.getRange('A2').values = [[subtitle]];
  sheet.getRange(`A2:${last}3`).format.wrapText = true;
  sheet.getRange('A5').write([headers, ...rows]);
  sheet.getRange(`A5:${last}5`).format = {fill:'#243B53',font:{name:'Arial',size:11,bold:true,color:'#FFFFFF'},wrapText:true,rowHeight:32,verticalAlignment:'center'};
  if (rows.length) {
    sheet.getRange(`A6:${last}${end}`).format.wrapText = true;
    sheet.getRange(`A6:${last}${end}`).format.verticalAlignment = 'top';
    sheet.getRange(`A6:${last}${end}`).format.rowHeight = rowHeight;
    for (let i = 0; i < rows.length; i++) if (i % 2 === 0) sheet.getRange(`A${i+6}:${last}${i+6}`).format.fill = '#F2F5F8';
    sheet.tables.add(`A5:${last}${end}`, true, tableName);
  }
  widths.forEach((w,i) => sheet.getRange(`${String.fromCharCode(65+i)}:${String.fromCharCode(65+i)}`).format.columnWidth = w);
  if (rows.length > 10) sheet.freezePanes.freezeRows(5);
}

let attained = 0;
for (const suite of ['manual', 'voice']) {
  const entries = Object.entries(run.cases).filter(([id,c]) => c.definition.suite === suite);
  const rows = entries.map(([id,c]) => {
    const ts = turns.filter(t => t.id === id), last = ts.at(-1), state = last?.booking_state || {};
    const db = c.events.findLast(e => e.type === 'database_snapshot')?.data;
    if (!db || !Number.isInteger(db.booking_count)) throw new Error(`Missing database evidence: ${id}`);
    const bookingId = db.bookings[0]?.booking_id || '';
    const booked = state.booking_status === 'booked' && db.booking_count === 1 && Boolean(bookingId);
    if (booked) attained++;
    const slots = db.bookings[0]?.slots || {};
    let actual;
    if (booked) {
      if (state.booking_id !== bookingId || !verified[id]?.booking_verified) throw new Error(`Unverified success: ${id}`);
      actual = `Đã lưu đúng một đơn.\nĐón: ${slots.pickup?.formatted}\nĐến: ${slots.destination?.formatted}\nXe: ${slots.vehicle_type?.value}; ${slots.passengers?.value} khách.\nGiờ đón: ${slots.pickup_time?.value}.\nBot: ${last.bot_response}`;
    } else {
      const reasons = {M04:'Đã hủy theo kịch bản, không tạo đơn.',M05:'Địa chỉ ngoài phạm vi phục vụ, không tạo đơn.',V13:'Yêu cầu tổng đài viên, không tạo đơn.',V14:'Địa chỉ ngoài phạm vi phục vụ, không tạo đơn.',V15:'Chỉ thử nhắc lại và nhận thông tin xe; chưa đủ dữ liệu đặt xe. Phần im lặng cần âm thanh thật.',V16:'Chỉ thử cung cấp loại xe; không tạo đơn. Micro/loa cần âm thanh thật.'};
      actual = (reasons[id] || 'Không có đơn đặt xe thành công.') + '\nBot: ' + (last?.bot_response || 'Không có phản hồi');
    }
    return [id,c.definition.title,null,ts.length,db.booking_count,state.booking_status || '',actual,bookingId,
      c.definition.expected,c.definition.turns.map((t,i) => `${i+1}. ${t}`).join('\n')];
  });
  const sheet = sheets[suite === 'manual' ? '5 ca manual' : '16 kich ban'];
  base(sheet,suite === 'manual' ? '5 ca manual' : '16 kịch bản',
    'Kết quả theo khả năng đặt xe: có một đơn đã lưu và trạng thái booked thì Đạt; còn lại Không đạt.',
    ['Mã','Nội dung','Kết quả','Số lượt','Số đơn','Trạng thái cuối','Kết quả thực tế / lý do','Booking ID','Mong đợi','Câu mẫu / bước'],
    rows,[8,36,15,9,9,20,64,39,58,62],suite === 'manual' ? 'ManualCases' : 'VoiceCases',180);
  rows.forEach((row,i) => {
    const r = i + 6;
    sheet.getRange(`C${r}`).formulas = [[`=IF(AND(E${r}=1,F${r}="booked",H${r}<>""),"Đạt","Không đạt")`]];
    const lineCount = Math.max(...[6,8,9].map(j => String(row[j]).split('\n').reduce((sum,line) => sum + Math.max(1,Math.ceil(line.length / (j === 9 ? 70 : 65))),0)));
    sheet.getRange(`A${r}:J${r}`).format.rowHeight = Math.max(100, Math.min(285,lineCount * 14 + 14));
  });
  sheet.getRange(`D6:E${rows.length+5}`).setNumberFormat('0');
  sheet.getRange(`C6:C${rows.length+5}`).conditionalFormats.add('cellIs',{operator:'equal',formula:'"Đạt"',format:{fill:'#DDF1E4',font:{color:'#17613C',bold:true}}});
  sheet.getRange(`C6:C${rows.length+5}`).conditionalFormats.add('cellIs',{operator:'equal',formula:'"Không đạt"',format:{fill:'#FCE3DE',font:{color:'#9C3020',bold:true}}});
}
if (attained !== 15 || turns.length !== 97 || pictures.length !== 97) throw new Error('Source totals differ from verified run');

const transcriptRows = turns.map(t => {
  const pos = pictures.findIndex(im => im.case_id === t.id && im.turn === t.turn);
  return [t.id,t.turn,t.user_message,t.bot_response,t.booking_state?.booking_status || '',t.elapsed_ms,pos >= 0 ? `Anh!${imageCell(pos)}` : ''];
});
base(sheets.Transcript,'Hội thoại thực tế','97 lượt khách/bot đã chạy. Thời gian là xử lý CLI, đơn vị ms.',
  ['Mã ca','Lượt','Khách nói','Bot trả lời','Trạng thái cuối lượt','Thời gian (ms)','Vị trí ảnh'],transcriptRows,[9,8,65,90,22,17,17],'TranscriptTable',115);
sheets.Transcript.getRange('B6:B102').setNumberFormat('0');
sheets.Transcript.getRange('F6:F102').setNumberFormat('#,##0.0');

const questionRows = verification.results.flatMap(r => r.questions.map(q => [r.case_id,q.turn,q.question,q.answer,q.source,q.answered ? 'Có' : 'Không',q.booking_slots_preserved ? 'Có' : 'Không']));
base(sheets['Hoi dap'],'Hỏi đáp thực tế','Câu hỏi về giá cước, loại xe, quy định và điểm đón. Nguồn lấy từ QA của lượt đã chạy.',
  ['Mã ca','Lượt','Câu hỏi','Câu trả lời','Nguồn','Có trả lời','Giữ dữ liệu chuyến'],questionRows,[9,8,56,105,35,16,23],'QuestionsTable',125);
sheets['Hoi dap'].getRange(`B6:B${questionRows.length+5}`).setNumberFormat('0');

base(sheets['Tong quan'],'Kết quả đặt xe ParrotGo','Đợt chạy ngày 12/10/2026. Cerebras qwen-3.8-27b, thinking tắt.',
  ['Chỉ tiêu','Giá trị','Diễn giải'],[
    ['Ca manual',null,'M01–M05'],['Kịch bản thoại',null,'V01–V16'],['Đạt',null,'Có một đơn đã lưu, trạng thái cuối booked và Booking ID'],
    ['Không đạt',null,'Không có đơn đặt xe thành công, gồm ca hủy và kiểm tra ngoại lệ'],
    ['Kịch bản thoại đạt',null,'V01–V12: đặt xe và hỏi đáp đã kiểm chứng'],
    ['Lượt hội thoại',null,'Hội thoại nguyên văn trong Transcript'],['Ảnh PNG',97,'Ảnh nhúng trong sheet Anh'],
    ['Câu hỏi có phản hồi',questionRows.length,'Câu trả lời và nguồn trong Hoi dap'],
    ['Tiêu chí','Đặt xe thành công','Đạt/Không đạt chỉ đánh giá việc lưu đơn. Ca hủy đúng vẫn ghi Không đạt vì không có đơn.'],
    ['Phạm vi','CLI và SQLite','Ảnh dựng từ transcript bằng HTML/CSS web. STT/TTS, micro và loa chưa kiểm chứng.'],
    ['Nguồn','run.json; booking-verification.json; render-manifest.json','Đợt '+runId]
  ],[29,41,90],'SummaryTable',45);
const summary = sheets['Tong quan'];
const summaryFormulas = {6:"=COUNTA('5 ca manual'!A6:A10)",7:"=COUNTA('16 kich ban'!A6:A21)",
  8:'=COUNTIF(\'5 ca manual\'!C6:C10,"Đạt")+COUNTIF(\'16 kich ban\'!C6:C21,"Đạt")',
  9:'=COUNTIF(\'5 ca manual\'!C6:C10,"Không đạt")+COUNTIF(\'16 kich ban\'!C6:C21,"Không đạt")',
  10:'=COUNTIF(\'16 kich ban\'!C6:C21,"Đạt")',11:"=COUNTA('Transcript'!A6:A102)"};
for (const [r,f] of Object.entries(summaryFormulas)) summary.getRange(`B${r}`).formulas = [[f]];
summary.getRange('B6:B13').setNumberFormat('0');
summary.getRange('A14:C16').format.rowHeight = 56;
summary.freezePanes.unfreeze();

const gallery = sheets.Anh;
const end = 5 + Math.ceil(pictures.length / 3) * stride;
gallery.showGridLines = false;
gallery.getRange(`A1:C${end}`).format.font = {name:'Arial',size:11,color:'#223247'};
gallery.getRange('A:C').format.columnWidth = 38;
gallery.getRange('A1').values = [['Ảnh hội thoại']];
gallery.getRange('A1').format.font = {name:'Arial',size:18,bold:true};
gallery.getRange('A1').format.rowHeight = 32;
gallery.getRange('A2:C3').merge();
gallery.getRange('A2').values = [['97 ảnh dùng giao diện HTML/CSS web và lời khách/bot thật từ CLI. Vị trí từng ảnh được ghi trong Transcript.']];
gallery.getRange('A2:C3').format.wrapText = true;
gallery.getRange(`A4:C${end}`).format.rowHeight = 20;
for (let i = 0; i < pictures.length; i++) {
  const im = pictures[i], row = 5 + Math.floor(i / 3) * stride, col = i % 3;
  gallery.getCell(row-1,col).values = [[`${im.case_id} - Lượt ${im.turn}`]];
  gallery.getCell(row-1,col).format.font = {name:'Arial',size:11,bold:true};
  gallery.images.add({dataUrl:'data:image/png;base64,'+im.bytes.toString('base64'),anchor:{from:{row,col},extent:{widthPx:imageWidth,heightPx:im.height*imageWidth/im.width}}});
}
console.log((await wb.inspect({kind:'table',range:"'Tong quan'!A5:C13",include:'values,formulas',tableMaxRows:9,tableMaxCols:3,maxChars:2500})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!|not implemented',options:{useRegex:true,maxResults:20},maxChars:800})).ndjson);
for (const [name,range] of [['Tong quan','A1:C16'],['5 ca manual','A1:J7'],['16 kich ban','A1:J7'],['Transcript','A1:G7'],['Hoi dap','A1:G7'],['Anh','A1:C23']]) {
  const preview = await wb.render({sheetName:name,range,scale:1,format:'png'});
  await fs.writeFile(path.join(out,name.replaceAll(' ','-')+'.png'),new Uint8Array(await preview.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(out,'ParrotGo_Ket_qua_moi_nhat_Dat_Khong_dat.xlsx'));
console.log('Exported: 15 Dat, 6 Khong dat; 21 cases, 97 turns, 97 embedded images.');
