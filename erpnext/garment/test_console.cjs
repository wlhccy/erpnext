// Run with Node.js from the patched ERPNext repository root.
const fs=require('node:fs');
const assert=require('node:assert/strict');
const files={};
for(const p of ['erpnext/www/garment-console.html','erpnext/garment/operations_ui.html','erpnext/garment/studio_ui.html','erpnext/garment/ledger_ui.html'])files[p]=fs.readFileSync(p,'utf8');
const fixtures={
  "Sales Order": [
    {
      "name": "SO0",
      "company": "C",
      "customer": "client",
      "delivery_date": "2026-12-08",
      "transaction_date": "2026-12-01",
      "total_qty": 4,
      "base_grand_total": 80
    },
    {
      "name": "SO1",
      "company": "C",
      "customer": "client",
      "delivery_date": "2026-12-08",
      "transaction_date": "2026-12-01",
      "total_qty": 4,
      "base_grand_total": 80
    }
  ],
  "Garment Order Style": [
    {
      "name": "s0",
      "garment_order": "g",
      "item_code": "shirt",
      "quantity": 5,
      "colour": "red",
      "size": "L"
    },
    {
      "name": "s1",
      "garment_order": "g",
      "item_code": "shirt",
      "quantity": 10,
      "colour": "red",
      "size": "L"
    }
  ],
  "Employee": [
    {
      "name": "e",
      "employee_name": "张",
      "company": "C"
    }
  ],
  "Garment Order": [
    {
      "name": "g",
      "company": "C",
      "sales_order": "SO0"
    }
  ],
  "Garment Piece Entry": [
    {
      "employee": "e",
      "quantity": 4,
      "amount": 30,
      "garment_order": "g",
      "order_style": "s0",
      "posting_date": "2026-12-01",
      "operation_name": "折边"
    },
    {
      "employee": "e",
      "quantity": 5,
      "amount": 30,
      "garment_order": "g",
      "order_style": "s1",
      "posting_date": "2026-12-01",
      "operation_name": "折边"
    }
  ],
  "Company": [
    {
      "name": "C",
      "default_currency": "CNY"
    }
  ],
  "Payment Entry": [
    {
      "name": "p1",
      "party": "e",
      "company": "C",
      "received_amount": 10,
      "paid_to_account_currency": "CNY",
      "payment_type": "Pay",
      "docstatus": 1,
      "posting_date": "2026-12-22",
      "paid_amount": 10,
      "paid_from_account_currency": "CNY"
    },
    {
      "name": "other",
      "party": "e",
      "company": "C",
      "received_amount": 30,
      "paid_to_account_currency": "CNY",
      "payment_type": "Pay",
      "docstatus": 1,
      "posting_date": "2026-12-22",
      "paid_amount": 30,
      "paid_from_account_currency": "CNY"
    }
  ],
  "Garment Wage Allocation": [
    {
      "payment": "p1",
      "company": "C",
      "employee": "e",
      "amount": 10
    },
    {
      "payment": "void",
      "amount": 30,
      "company": "C",
      "employee": "e"
    }
  ]
};
const check=async (f,test,empty=false)=>{
const s=f['erpnext/www/garment-console.html'].split('<script>')[1].split('</script>')[0].replace(/{% include "([^"]+)" %}/g,(m,x)=>f[x]).replace(/{% (?:end)?raw %}/g,'').replace(/{{ .*? }}/g,"''");
new Function(s);
const extract=(a,b)=>s.slice(s.indexOf(a),s.indexOf(b,s.indexOf(a)));
const code="const $=()=>({}),document={addEventListener(){}},esc=String;"+extract('const groups=','const icons=')+extract('const slug=','function show')+extract('const action=','async function home')+extract('async function floorData','async function shopFloor')+extract("const studioNames=","navigate(decodeURIComponent(location.hash.slice(1)))");
return await new Function('list','api','empty',code+`return (async()=>{
 let c=0,errors=[];
 for(const n of Object.keys(specs)){
  const count=ledgerPages.includes(n)?(ledgerPages.indexOf(n)<3?11:5):studioNames.includes(n)?n==='借样管理'?8:1:(variants[n]?.length||1);
  for(let t=0;t<count;t++){
   try{let state={q:{},p:1,size:12,variant:t,tab:t,month:'2026-12',from:'2026-12-01',to:'2026-12-31'};
    let r=ledgerPages.includes(n)?await ledgerData(n,t):studioNames.includes(n)?await studioData(n,state):await dataset(n,state);
    if(!Array.isArray(r.rows)||!r.cols)throw Error('invalid result');
    if(r.d&&!layouts[r.d])throw Error('missing layout '+r.d);
    if(!empty&&n==='经营分析'&&!t&&r.rows[0]?.base_grand_total!==160)throw Error('monthly total');
if(!empty&&n==='爆款排行'&&!t&&r.rows[0]?.quantity!==15)throw Error('style');
if(!empty&&n==='生产统计'&&t===2&&r.rows[0]?.quantity!==9)throw Error('employee');
if(!empty&&n==='工资结算'&&!t&&r.rows[0]?.balance!==50)throw Error('pay');
insight(n,r.rows,r.cols);reportTools(n,state,r.summary);c++
   }catch(e){errors.push([n,t,e.message])}
  }
 }
 return [Object.keys(specs).length,c,errors]
})()`)(test,async()=>[],empty)
};
Promise.all([check(files,async n=>structuredClone(fixtures[n]||[])),check(files,async()=>[],true)]).then(results=>{for(const [pages,views,errors] of results){
 assert.deepEqual(errors,[]);
 assert.equal(pages,37);
 assert.equal(views,132);
 console.log('PASS',pages,'menus',views,'view combinations');}
});

const source=files['erpnext/www/garment-console.html'];
const helpers=source.slice(source.indexOf('function floorKey('),source.indexOf('async function shopFloor('));
const {floorKey,floorSelection,floorJump}=new Function(helpers+';return {floorKey,floorSelection,floorJump}')();
const a={name:'style1',refs:['bundle:1','bundle:2'],garment_order:'SO1',item_code:'T',size:'M'};
const b={...a,name:'style2',refs:['bundle:3'],size:'L'};
const ids=new Set([floorKey(a),floorKey(b)]);
const fresh={...a,refs:[...a.refs].reverse()};
assert.deepEqual([...floorSelection([fresh,b],ids)],[fresh,b]);
assert.deepEqual([...floorSelection([b],ids)],[b]);
assert.deepEqual([...floorSelection([a,b],ids)],[b]);
assert.equal(floorSelection([{...b,refs:['bundle:4']}],ids).size,0);
const old={q:{colour:'蓝'},p:4,size:24};
const jump=floorJump(a,'生产单',old);
assert.equal(jump.focus.name,'style1');
assert.equal(jump.previous,old);
assert.equal(jump.hideDone,false);
assert.equal(jump.mode,0);
assert.equal(jump.cutTab,0);
assert.equal(floorJump(b,'生产单',jump).previous,old);
assert.equal(old.p,4);
console.log('PASS selection, stale targets, style navigation and list restoration');
