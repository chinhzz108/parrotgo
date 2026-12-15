import os,sys,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from src.db.chroma_client import chroma_faq_client
queries=['Có những loại xe nào?','Có thể hẹn giờ đón không?','Tôi có thể thêm điểm dừng không?','Có được mang chó lên xe không?','Mang mèo trong lồng được không?','Trẻ em tính là một người không?','Có ghế trẻ em không?','Thanh toán bằng thẻ được không?','Trả tiền mặt được không?','Có xuất hóa đơn VAT không?','Đi sân bay có phụ phí không?','Hủy chuyến mất tiền không?','Đi xe máy tối đa bao nhiêu người?','Có xe 16 chỗ không?','Có xe lăn lên xe được không?','Xe có chở đồ dễ cháy không?','Có chở hàng đông lạnh không?','Giá cước bao nhiêu mỗi km?','Tài xế bao lâu đến?','Mất đồ trên xe thì làm sao?','Tôi đi Sa Pa được không?','Đi lúc 3 giờ sáng được không?','Can I bring a pet?','asdfghjkl xyz 123']
rows=[]
for q in queries:
 tick=time.perf_counter()
 try:res=chroma_faq_client.search_faq_policy(q);rows.append({'input':q,'seconds':time.perf_counter()-tick,'result':res})
 except Exception as e:rows.append({'input':q,'exception':type(e).__name__,'seconds':time.perf_counter()-tick})
Path(__file__).with_name('rag-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2,default=str),encoding='utf8')
print(json.dumps({'queries':len(rows),'records':chroma_faq_client.count(),'rows':rows},ensure_ascii=False,default=str))
