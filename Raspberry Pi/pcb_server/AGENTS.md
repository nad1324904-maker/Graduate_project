# PCB INSPECTION PROJECT

## 1. Tong quan du an

Du an su dung Python va OpenCV de kiem tra
chat luong lap rap linh kien tren mach PCB.

Cac chuc nang:
- Dinh vi linh kien tren PCB
- Khoanh vung linh kien bang chuot
- Can chinh anh PCB
- Phat hien linh kien bi thieu
- Kiem tra chieu lap IC

## 2. Cau truc ma nguon

core/locate_components.py:
Dinh vi cac linh kien tren PCB.

tools/annotate_and_compare.py:
Danh dau linh kien va so sanh anh.

core/make_config.py:
Tao du lieu cau hinh.

core/align.py:
Can chinh anh kiem tra voi anh tham chieu.

core/check_presence.py:
Kiem tra linh kien co mat hay bi thieu.

core/check_orientation.py:
Kiem tra chieu lap cua IC.

## 3. Du lieu

So do thu muc day du: README.md. Bo du lieu setup co dinh hien hanh:
ffi/datasets/2026-11-29_co_hop/ (config_co_hop_DRAFT.json, co hop che chan).
Du lieu setup cu nam trong ffi/legacy/.

ffi/legacy/configs/truth.json:
Du lieu tham chieu.

ffi/legacy/configs/config.json:
Thong so cau hinh kiem tra.

ffi/legacy/board.jpg:
Anh PCB tham chieu (setup cu).

test.jpg:
Anh PCB dung de kiem tra.

thieu_tro.png:
Anh PCB dung de kiem tra thieu linh kien.

board_ok.jpg:
Anh PCB dung, neu file nay ton tai.

## 4. Van de hien tai

Thuat toan nhan dien chieu IC dang tra ve
ket qua khong chinh xac.

Can kiem tra:
- Thuat toan can chinh anh
- Toa do va kich thuoc ROI
- Cac phep bien doi xoay va phoi canh
- Cach trich xuat dac trung IC
- Nguong phan loai
- Du lieu tham chieu trong JSON

Khong duoc ket luan IC lap nguoc neu chua
co du lieu xac dinh chieu lap dung.

## 5. Quy tac khi sua code

1. Phan tich code hien tai truoc khi sua.
2. Giai thich nguyen nhan loi.
3. Uu tien sua nho, de kiem thu.
4. Khong xoa cac chuc nang dang hoat dong.
5. Khong tu y sua truth.json hoac config.json.
6. Khong thay the anh that bang anh gia lap.
7. Khong ghi de anh goc khi kiem thu.
8. Kiem tra anh huong den check_presence.py.
9. Bao cao cac truong hop chua duoc kiem chung.

## 6. Moi truong

Codex Cloud:
- Python 3
- numpy
- opencv-python-headless

Windows:
- Python 3
- numpy
- opencv-python

Khong su dung cv2.imshow trong Codex Cloud.
Cac thao tac GUI va khoanh vung bang chuot
phai chay tren Windows.

## 7. Kiem thu

- Kiem tra cu phap Python.
- Su dung anh PCB that trong repository.
- Chay kiem thu khong can GUI.
- Luu anh ket qua thanh file moi neu can.
- So sanh ket qua voi du lieu tham chieu.
- Phan biet gia thuyet va ket qua da xac minh.

## 8. Bao cao

Tra loi bang tieng Viet.

Khi hoan thanh cong viec, bao cao:
- Nguyen nhan loi
- Cac file da thay doi
- Noi dung thuat toan duoc sua
- Lenh chay kiem thu
- Ket qua kiem thu
- Cac van de con ton tai

## 9. Nguyen tac lam viec cua AI Agent

Bo sung theo bon nguyen tac Karpathy Guidelines, da dieu chinh cho du an PCB.
Nguon tham khao la nhanh main cua repository duoc doc ngay 04/11/2026.
https://github.com/multica-ai/andrej-karpathy-skills

### 9.1. Lam ro truoc khi sua

- Doc docs/CODEX_HANDOFF.md de nam trang thai, mau anh va gioi han da ghi nhan.
- Neu gia dinh anh huong den ket qua, neu ro gia dinh va cach kiem chung.
- Chi hoi khi thieu thong tin quan trong chua co trong code, du lieu hoac lich su.
  Voi lua chon don gian, co the dao nguoc, tu xu ly trong pham vi da duoc giao.

### 9.2. Giai phap vua du

- Tai su dung logic va thu vien dang co khi phu hop.
- Chi them tinh nang, dependency, lop truu tuong hoac cau hinh khi yeu cau can den.
- Uu tien code de doc va de kiem chung, tranh rut gon thanh bieu thuc kho hieu.

### 9.3. Sua dung pham vi

- Moi thay doi phai gan voi yeu cau hoac loi dang xu ly.
- Giu phong cach code hien co, chi chinh format va comment khi lien quan.
- Code cu khong dung nhung ngoai pham vi thi ghi nhan de xu ly sau.
- Don import, bien va ham tro nen thua do chinh thay doi dang thuc hien.

### 9.4. Hoan thanh bang ket qua kiem chung

- Xac dinh tieu chi thanh cong truoc khi sua. Viec nhieu buoc can ke hoach ngan
  voi cach kiem tra tung buoc. Dieu chinh muc do kiem tra theo quy mo thay doi.
- Tai hien loi bang dau vao cu the truoc khi sua, them test hoi quy khi can.
- Chay lai cac kiem tra lien quan va doi chieu baseline sau thay doi.
- Ghi ro test dat, loi, bo qua va phan chua chay duoc cung nguyen nhan.

### 9.5. Ap dung vao kiem tra PCB

- Xac nhan anh mau, do phan giai, phep xoay va he toa do ROI truoc khi so sanh.
- Dung nhan chieu da xac nhan de doi chieu, giu UNKNOWN/unsure khi thieu bang chung.
- Thay nguong can co anh that va phep doi chieu chung minh, luu ket qua moi
  de so sanh voi baseline. Tap da dung dieu chinh can danh dau la tap phat trien.
- Phan biet kiem thu logic, kiem tra tren anh luu va chay phan cung thuc te.
- Khi doi alignment hoac cach tach bo, kiem tra ca presence va orientation.

### 9.6. Pham vi tham khao

Da doc CLAUDE.md, CURSOR.md, EXAMPLES.md, README.md, README.zh.md,
skills/karpathy-guidelines/SKILL.md, .cursor/rules/karpathy-guidelines.mdc,
.claude-plugin/marketplace.json va .claude-plugin/plugin.json.
Phan tren dien giai cac nguyen tac de dung cung quy tac rieng cua PCB.
