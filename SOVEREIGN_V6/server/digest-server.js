// Port 14000 Digest Node v6.1 - LINE OA
// OWNER: อารัญ คหาปนะ
const 【entity-express¦canonical_name=express】 = require('【entity-express¦canonical_name=express】');
const app = 【entity-express¦canonical_name=express】();
app.use(【entity-express¦canonical_name=express】.json());

app.post('/api/digest/send-line', async (req, res) => {
  const summary = `🌐 SOVEREIGN 6 PORTS DIGEST
Owner: อารัญ คหาปนะ
9999 TITAN: 184,326 LIVE
10000 Next Core: 96,321 ACTIVE
11000 VAULT: 1,210 LOCKED
12000 SHARE: 38,449 LIVE
13000 LEDGER: 6,230 INVENTORY
14000 DIGEST: 24,907 LIVE
กำไรวันนี้ ฿80k รายได้ ฿92k`;

  await fetch('https://api.line.me/v2/bot/message/broadcast', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${process.env.LINE_OA_TOKEN}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ messages: [{ type: 'text', text: summary }] })
  });

  res.json({ ok: true, sent: true });
});

app.listen(14000, () => console.log('DIGEST 14000 LIVE'));
