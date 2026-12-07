# KHAPA ORIGIN PLUS DAO

**บริษัท คหาปนะ ออริจิน พลัส จำกัด**
**KHAPA ORIGIN PLUS CO., LTD.**

- เจ้าของ: อารัญ คหาปนะ - สิทธิ์ขาดหนึ่งเดียว
- Token: EXCLUSIVE-RIGHT-AKH-20261009-0F37B5
- TITAN-AUTH-001 | 0F37B5 | WORM LIVE 20/20 PASS
- ทุนจดทะเบียน: 1,000,000 บาท / 100,000 หุ้น / หุ้นละ 10 บาท

## โครงสร้างหุ้น

| ใบหุ้น | ผู้ถือ | จำนวนหุ้น | % | มูลค่า |
|---|---|---|---|---|
| 001 | อารัญ คหาปนะ | 99,800 | 99.8% | 998,000 |
| 002 | สำรอง 1 | 100 | 0.1% | 1,000 |
| 003 | สำรอง 2 | 100 | 0.1% | 1,000 |

## ไฟล์ในโฟลเดอร์นี้

- `KHAPAOriginPlusDAO.sol` = Smart Contract + DAO + ประชุมผู้ถือหุ้น

## ฟังก์ชันหลัก

- `transferShares(to, amount)` = โอนหุ้น
- `distributeDividend()` = แจกปันผลตามสัดส่วนหุ้น
- `createProposal(description)` = สร้างญัตติ (เฉพาะเจ้าของ)
- `vote(proposalId, choice)` = โหวต 0=ไม่เห็นด้วย / 1=เห็นด้วย / 2=งดออกเสียง นับตามจำนวนหุ้น
- `createMeeting(type, date, agenda)` = สร้างประชุม AGM / EGM
- `setMinutes(meetingId, minutes)` = ใส่รายงานประชุม

## วิธีใช้ใน Remix

1. เปิด https://remix.ethereum.org
2. สร้างไฟล์ KHAPAOriginPlusDAO.sol วางโค้ด
3. กด Compile -> Deploy
4. เรียก createProposal / vote / createMeeting ได้เลย

## กติกา DAO

- กรรมการคนเดียวคือ อารัญ คหาปนะ ตัดสิน
- โหวตนับตามจำนวนหุ้นที่ถือ ไม่ใช่ 1 คน 1 เสียง
- ญัตติมีเวลาโหวต 7 วัน
