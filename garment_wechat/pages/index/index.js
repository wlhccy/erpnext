const app=getApp();
Page({
  data:{loggedIn:false,username:"",password:"",busy:false,code:"",month:new Date().toISOString().slice(0,7),quantity:""},
  username(e){this.setData({username:e.detail.value})},
  password(e){this.setData({password:e.detail.value})},
  quantity(e){this.setData({quantity:e.detail.value})},
  error(e){wx.showToast({title:e.message||"操作失败",icon:"none"})},
  async login(){
    this.setData({busy:true});
    try{await app.request("login",{usr:this.data.username,pwd:this.data.password},"POST");const session = await app.request("erpnext.garment.api.employee_session");app.csrfToken=session.csrf_token;this.setData({loggedIn:true,password:""});}
    catch(e){this.error(e)}finally{this.setData({busy:false})}
  },
  scan(){
    wx.scanCode({onlyFromCamera:true,scanType:["qrCode"],success:async result=>{
      try{const order=await app.request("erpnext.garment.api.get_order",{code:result.result});
        this.setData({code:result.result,order,style:null,operation:null,quantity:"",styleIndex:0,operationIndex:0});this.requestId=null;
        if(order.styles.length===1)this.selectStyle({detail:{value:0}});
      }catch(e){this.error(e)}
    }});
  },
  selectStyle(e){
    const index=Number(e.detail.value);const style=this.data.order.styles[index];
    if (this.data.order.status !== "进行中") return this.error(new Error("订单尚未投产或已完成"));
    if ((style.mode==="工票扫码")!==Boolean(this.data.order.bundle)) return this.error(new Error("请扫描该款式对应的订单或分扎工票二维码"));
    this.setData({styleIndex:index,style,operation:null,operationIndex:0,quantity:""});this.requestId=null;
  },
  selectOperation(e){const index=Number(e.detail.value);this.setData({operationIndex:index,operation:this.data.style.operations[index],quantity:this.data.order.bundle_quantity?String(this.data.order.bundle_quantity):""});this.requestId=null;},
  async submit(){
    if(this.data.busy)return;
    const {code,style,operation,quantity}=this.data;
    if(!Number.isInteger(Number(quantity))||Number(quantity)<=0)return this.error(new Error("请输入正整数"));
    this.requestId=this.requestId||Date.now()+"-"+Math.random().toString(36).slice(2)+"-"+Math.random().toString(36).slice(2);
    this.setData({busy:true});
    try{const result=await app.request("erpnext.garment.api.record_piece",{code,style_id:style.id,operation_id:operation.id,quantity,request_id:this.requestId},"POST");
      this.requestId=null;
      wx.showToast({title:"已登记 "+result.amount+"元",icon:"success"});
      this.setData({style:null,operation:null,quantity:""});
      const order=await app.request("erpnext.garment.api.get_order",{code});this.setData({order});
    }catch(e){this.error(e)}finally{this.setData({busy:false})}
  },
  selectMonth(e){this.setData({month:e.detail.value});this.wages()},
  async wages(){try{const wage=await app.request("erpnext.garment.api.my_wages",{month:this.data.month});this.setData({wage})}catch(e){this.error(e)}}
});
