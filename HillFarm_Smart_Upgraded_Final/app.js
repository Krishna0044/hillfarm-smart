(() => {
"use strict";
const $=id=>document.getElementById(id);

// ── State ─────────────────────────────────────────────────────────────────────
const state={
  moisture:61,temp:26,humidity:68,rain:65,rainDetected:false,
  weatherSource:"Sample environment data",history:[],
  soilType:"loamy",irrigationState:"CHECK_FIRST",irrigationCountdown:0,
  locationName:"Coorg, Karnataka",lat:12.4244,lon:75.7382,
  alerts:[],_lastIrrigationState:null,_rainPausedAt:null
};

// ── Utility ───────────────────────────────────────────────────────────────────
const pageNames={overview:"Overview",sensors:"Sensor simulator",weatherForecast:"Weather forecast",irrigation:"Irrigation planner",crops:"Crop advisor",terrain:"Hillside advisory",history:"Data & reports",disease:"Plant disease detection",assistant:"AI farming assistant",farms:"Farm management",analytics:"Advanced analytics",notifications:"Notifications center",hardware:"Hardware configuration",settings:"Settings"};
let toastTimer;
function toast(msg){const el=$("toast");if(!el)return;el.textContent=msg;el.classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove("show"),2600)}
function setPage(p){document.querySelectorAll(".page").forEach(e=>e.classList.toggle("active",e.id==="page-"+p));document.querySelectorAll(".nav").forEach(e=>e.classList.toggle("active",e.dataset.page===p));const crumb=$("crumb");if(crumb)crumb.textContent=pageNames[p]||"Overview";const sb=$("sidebar");if(sb)sb.classList.remove("open");scrollTo({top:0,behavior:"smooth"});if(p==="history")renderHistory();if(window.onHillFarmPageChange)window.onHillFarmPageChange(p)}
document.querySelectorAll("[data-page]").forEach(b=>b.onclick=()=>setPage(b.dataset.page));
document.querySelectorAll("[data-goto]").forEach(b=>b.onclick=()=>setPage(b.dataset.goto));
if($("menu"))$("menu").onclick=()=>{$("sidebar")&&$("sidebar").classList.toggle("open");};
function moistureLabel(v){return v<25?"Dry":v<=60?"Moderate":"Wet"}

// ── FEATURE 1: Auto-detect location ──────────────────────────────────────────
async function detectLocation(){
  const locInput=$("location");
  locInput.value="📍 Detecting...";
  locInput.disabled=true;
  try{
    // 1. Try ESP32 WiFi location first if IP is set
    const ip=($("espIpInput")||{}).value||"";
    if(ip){
      try{
        const r=await fetch("http://"+ip+"/location",{signal:AbortSignal.timeout(2000)});
        if(r.ok){
          const d=await r.json();
          if(d.lat&&d.lon){
            state.lat=d.lat;state.lon=d.lon;
            state.locationName=d.name||("GPS "+d.lat.toFixed(3)+","+d.lon.toFixed(3));
            locInput.value=state.locationName;
            locInput.disabled=false;
            return;
          }
        }
      }catch(e){}
    }
    // 2. Browser geolocation
    if(!navigator.geolocation)throw new Error("Geolocation not supported");
    const pos=await new Promise((res,rej)=>navigator.geolocation.getCurrentPosition(res,rej,{timeout:8000}));
    state.lat=pos.coords.latitude;
    state.lon=pos.coords.longitude;
    // Reverse geocode via Open-Meteo search nearest location
    const r=await fetch("https://geocoding-api.open-meteo.com/v1/search?name=&latitude="+state.lat+"&longitude="+state.lon+"&count=1&language=en&format=json").catch(()=>null);
    let name="GPS "+state.lat.toFixed(3)+","+state.lon.toFixed(3);
    if(r&&r.ok){
      const d=await r.json();
      if(d.results&&d.results.length){
        name=d.results[0].name+(d.results[0].admin1?", "+d.results[0].admin1:"");
      }
    }
    state.locationName=name;
    locInput.value=name;
    toast("Location detected: "+name);
  }catch(e){
    locInput.value=state.locationName;
    toast("Location detection failed — using default.");
  }finally{
    locInput.disabled=false;
  }
}

// Use My Location button
const useLocBtn=document.createElement("button");
useLocBtn.className="btn outline tiny";useLocBtn.textContent="📍 Use My Location";
useLocBtn.onclick=()=>detectLocation();
const locDiv=document.querySelector(".location");
if(locDiv)locDiv.appendChild(useLocBtn);

// ── FEATURE 3: Alert system ───────────────────────────────────────────────────
const ALERT_ICONS={
  IRRIGATION_START:"🚿",RAIN_INCOMING:"🌧️",RAIN_CLEARED:"✅",
  HIGH_MOISTURE:"💧",LOW_MOISTURE:"⚠️",TEMP_ALERT:"🌡️"
};
const ALERT_MSGS={
  IRRIGATION_START:"Soil dry, start irrigation now",
  RAIN_INCOMING:"Rain forecast/detected — pause irrigation",
  RAIN_CLEARED:"Rain has cleared, check soil and resume",
  HIGH_MOISTURE:"Soil moisture very high (>80%), avoid watering",
  LOW_MOISTURE:"Soil critically dry (<20%), urgent irrigation needed",
  TEMP_ALERT:"Temperature extreme detected"
};

function triggerAlert(type){
  if(state.alerts.length&&state.alerts[state.alerts.length-1].type===type)return;
  const alert={type,time:new Date().toISOString(),message:ALERT_MSGS[type]||type};
  state.alerts.push(alert);
  if(state.alerts.length>20)state.alerts.shift();
  showAlertBanner(type,ALERT_ICONS[type]+" "+ALERT_MSGS[type]);
  renderAlertLog();
}

function showAlertBanner(type,msg){
  const banner=$("alertBanner");
  if(!banner)return;
  banner.className="alert-banner";
  if(type==="RAIN_INCOMING"||type==="RAIN_CLEARED")banner.classList.add("rain");
  else if(type==="IRRIGATION_START")banner.classList.add("irrigate");
  else if(type==="HIGH_MOISTURE")banner.classList.add("hold");
  else banner.classList.add("check");
  $("alertBannerText").textContent=msg;
  banner.style.display="flex";
}

function dismissAlert(){const b=$("alertBanner");if(b)b.style.display="none";}
const alertDismissBtn=$("alertDismiss");
if(alertDismissBtn)alertDismissBtn.onclick=dismissAlert;

function renderAlertLog(){
  const el=$("alertLogRows");
  if(!el)return;
  if(!state.alerts.length){el.innerHTML='<tr><td colspan="3">No alerts yet.</td></tr>';return;}
  el.innerHTML=state.alerts.slice().reverse().map(a=>`<tr><td>${new Date(a.time).toLocaleString()}</td><td>${ALERT_ICONS[a.type]||"ℹ"} ${a.type}</td><td>${a.message}</td></tr>`).join("");
}

// ── FEATURE 2: Smart rain-based irrigation decision engine ───────────────────
let irrigationCountdownTimer=null;

function checkIrrigationState(){
  const {moisture,humidity,rain,rainDetected}=state;
  let newState;
  if(humidity>=85||rain>=15||rainDetected){
    newState="RAIN_PAUSE";
    if(state.irrigationState!=="RAIN_PAUSE"){
      state._rainPausedAt=Date.now();
      triggerAlert("RAIN_INCOMING");
    }
  } else if(state.irrigationState==="RAIN_PAUSE"){
    // Rain just cleared
    newState="POST_RAIN_CHECK";
    triggerAlert("RAIN_CLEARED");
    // 10-min countdown then auto-evaluate
    if(irrigationCountdownTimer)clearTimeout(irrigationCountdownTimer);
    state.irrigationCountdown=10;
    updateIrrigationCountdown();
    irrigationCountdownTimer=setTimeout(()=>{state.irrigationCountdown=0;checkIrrigationState();},600000);
  } else if(state.irrigationState==="POST_RAIN_CHECK"){
    // Stay in POST_RAIN_CHECK until countdown finishes (handled by timer)
    newState="POST_RAIN_CHECK";
  } else if(moisture<25&&!rainDetected){
    newState="IRRIGATE";
    if(moisture<20)triggerAlert("LOW_MOISTURE");
    else triggerAlert("IRRIGATION_START");
  } else if(moisture>70){
    newState="HOLD_HIGH_MOISTURE";
    if(moisture>80)triggerAlert("HIGH_MOISTURE");
  } else {
    newState="CHECK_FIRST";
  }
  if(newState)state.irrigationState=newState;
  if(state.temp>38||state.temp<5)triggerAlert("TEMP_ALERT");
  renderIrrigationStatePanel();
}

function updateIrrigationCountdown(){
  if(state.irrigationCountdown<=0)return;
  renderIrrigationStatePanel();
  setTimeout(()=>{
    state.irrigationCountdown=Math.max(0,state.irrigationCountdown-1);
    updateIrrigationCountdown();
  },60000);
}

function renderIrrigationStatePanel(){
  const panel=$("irrigationStatePanel");
  if(!panel)return;
  const s=state.irrigationState;
  const badges={
    IRRIGATE:{label:"START IRRIGATION",cls:"badge-irrigate",icon:"🚿"},
    RAIN_PAUSE:{label:"RAIN PAUSE",cls:"badge-rain",icon:"🌧️"},
    POST_RAIN_CHECK:{label:"POST-RAIN CHECK",cls:"badge-check",icon:"✅"},
    HOLD_HIGH_MOISTURE:{label:"HOLD — SOIL SATURATED",cls:"badge-hold",icon:"💧"},
    CHECK_FIRST:{label:"CHECK FIRST",cls:"badge-check",icon:"🌱"}
  };
  const b=badges[s]||badges.CHECK_FIRST;
  let extra="";
  if(s==="RAIN_PAUSE"&&state.irrigationCountdown>0){
    extra=`<p class="ir-countdown">Re-checking in <b>${state.irrigationCountdown} minute${state.irrigationCountdown===1?"":"s"}</b></p>`;
  }
  if(s==="POST_RAIN_CHECK"){
    extra=`<p class="ir-recheck">🌤 Rain has cleared — checking soil now...</p>`;
    if(state.irrigationCountdown>0){
      extra+=`<p class="ir-countdown">Starting irrigation check in <b>${state.irrigationCountdown} min</b></p>`;
    }
  }
  const msgs={
    IRRIGATE:"Stop irrigation, rain likely — waiting",
    RAIN_PAUSE:"Stop irrigation, rain likely — waiting",
    POST_RAIN_CHECK:"Rain has cleared, evaluating soil conditions",
    HOLD_HIGH_MOISTURE:"Soil saturated, hold all irrigation",
    CHECK_FIRST:"Check soil conditions before deciding"
  };
  panel.innerHTML=`
    <div class="irrigation-state-card">
      <div class="ir-badge ${b.cls}">
        <span class="ir-badge-icon">${b.icon}</span>
        <span class="ir-badge-label">${b.label}</span>
      </div>
      <p class="ir-message">${msgs[s]||""}</p>
      ${extra}
      <small class="ir-updated">Last evaluated: ${new Date().toLocaleTimeString()}</small>
    </div>`;
}

// ── FEATURE 4: Crop advisory — season detection ───────────────────────────────
function detectSeason(){
  const m=new Date().getMonth()+1;// 1-12
  if(m>=6&&m<=10)return{name:"Kharif",label:"🌧 Kharif (Monsoon)",crops:["millet","beans","turmeric","ginger"]};
  if(m>=11||m<=3)return{name:"Rabi",label:"❄ Rabi (Winter)",crops:["potato","apple","wheat"]};
  return{name:"Zaid",label:"☀ Zaid (Summer)",crops:["coffee","pepper","tea"]};
}

function renderSeasonBadge(){
  const el=$("seasonBadge");
  if(!el)return;
  const s=detectSeason();
  el.textContent="🌿 Current Season: "+s.label;
}

function renderLiveDataMatch(topCrop){
  const el=$("liveDataMatch");
  if(!el||!topCrop)return;
  const db=datasetBounds[topCrop.id];
  if(!db){el.innerHTML="";return;}
  function check(val,min,max,unit){
    const ok=val>=min&&val<=max;
    const warn=Math.abs(val-(min+max)/2)<=(max-min)*0.65;
    return ok?`<span class="ldm-ok">✅ ${val}${unit} (ideal ${min}–${max}${unit})</span>`:warn?`<span class="ldm-warn">⚠ ${val}${unit} (ideal ${min}–${max}${unit})</span>`:`<span class="ldm-bad">❌ ${val}${unit} (ideal ${min}–${max}${unit})</span>`;
  }
  el.innerHTML=`
    <div class="live-data-match">
      <h4>📊 Live Data Match — ${topCrop.name}</h4>
      <div class="ldm-row"><b>Temperature:</b> ${check(state.temp,db.temp[0],db.temp[1],"°C")}</div>
      <div class="ldm-row"><b>Humidity:</b> ${check(state.humidity,db.hum[0],db.hum[1],"%")}</div>
      <div class="ldm-row"><b>Soil Moisture:</b> <span class="ldm-info">ℹ ${state.moisture}% (crop-specific field calibration needed)</span></div>
    </div>`;
}

// ── Original advice function (kept) ──────────────────────────────────────────
function advice(){if(state.rainDetected||state.rain>=10)return{title:"Wait and reassess",summary:"Rain is detected or forecast. Check soil moisture again after rainfall and avoid unnecessary watering.",decision:"Wait for rain",detail:"Recheck root-zone moisture after the rain event.",icon:"🌧️"};if(state.moisture<25)return{title:"Irrigation may be needed",summary:"The simulated soil reading is low and little rain is expected. Check the crop's root zone before applying water.",decision:"Check, then irrigate",detail:"Confirm the root zone is dry and irrigate according to crop needs.",icon:"💧"};if(state.moisture>60)return{title:"Avoid overwatering",summary:"The simulated soil reading is relatively high. Check drainage and wait for moisture to decrease before adding water.",decision:"Hold irrigation",detail:"Avoid adding water while the soil is already moist.",icon:"🌿"};return{title:"Check soil before watering",summary:"Moisture is in the moderate demonstration range. Check the root zone and crop needs before irrigating.",decision:"Check first",detail:"Verify root-zone moisture and crop needs before deciding.",icon:"🌱"}}

// ── Chart ─────────────────────────────────────────────────────────────────────
function chart(){const c=$("chart");if(!c)return;const r=c.getBoundingClientRect(),dpr=devicePixelRatio||1;c.width=Math.max(300,r.width*dpr);c.height=170*dpr;const x=c.getContext("2d");x.scale(dpr,dpr);const w=c.width/dpr,h=170,p={l:28,r:8,t:12,b:25},rows=state.history.slice(-8),pw=w-p.l-p.r,ph=h-p.t-p.b;x.clearRect(0,0,w,h);x.font="9px system-ui";x.textAlign="right";x.textBaseline="middle";[0,25,50,75,100].forEach(v=>{const y=p.t+ph-v/100*ph;x.strokeStyle="#edf1eb";x.beginPath();x.moveTo(p.l,y);x.lineTo(w-p.r,y);x.stroke();x.fillStyle="#9aa49a";x.fillText(v,p.l-7,y)});[{k:"moisture",c:"#65a978"},{k:"humidity",c:"#6ba6d4"}].forEach(s=>{x.beginPath();rows.forEach((a,i)=>{const xx=p.l+(rows.length===1?pw/2:i/(rows.length-1)*pw),yy=p.t+ph-a[s.k]/100*ph;i?x.lineTo(xx,yy):x.moveTo(xx,yy)});x.strokeStyle=s.c;x.lineWidth=2;x.stroke();rows.forEach((a,i)=>{const xx=p.l+(rows.length===1?pw/2:i/(rows.length-1)*pw),yy=p.t+ph-a[s.k]/100*ph;x.beginPath();x.arc(xx,yy,2.5,0,Math.PI*2);x.fillStyle=s.c;x.fill()})});x.textAlign="center";x.textBaseline="top";x.fillStyle="#9aa49a";rows.forEach((a,i)=>{if(rows.length>5&&i%2)x.fillText("",0,0);else x.fillText(a.timeLabel,p.l+(rows.length===1?pw/2:i/(rows.length-1)*pw),h-p.b+8)})}

// ── Update ────────────────────────────────────────────────────────────────────
function update(){
  if($("mMoisture"))$("mMoisture").textContent=state.moisture+"%";
  if($("moistureBar"))$("moistureBar").style.width=state.moisture+"%";
  if($("mMoistureState"))$("mMoistureState").textContent=moistureLabel(state.moisture);
  if($("mTemp"))$("mTemp").textContent=state.temp+"°";
  if($("mTempState"))$("mTempState").textContent=state.temp>35?"Hot":state.temp<10?"Cool":"Comfortable";
  if($("mHumidity"))$("mHumidity").textContent=state.humidity+"%";
  if($("humidityBar"))$("humidityBar").style.width=state.humidity+"%";
  if($("mHumidityState"))$("mHumidityState").textContent=state.humidity>80?"High":state.humidity<35?"Low":"Moderate";
  if($("mRain"))$("mRain").textContent=state.rain+" mm";
  if($("mRainState"))$("mRainState").textContent=state.rain>=10||state.rainDetected?"Rain likely":"Low forecast";
  if($("fieldState"))$("fieldState").textContent=moistureLabel(state.moisture)+" moisture";
  if($("rainSource"))$("rainSource").textContent=state.rainDetected?"MANUAL / SENSOR RAIN DETECTED":"WEATHER API · "+(state.weatherSource==="Live forecast"?"Open-Meteo Forecast":"Sample Baseline");
  const a=advice();
  if($("adviceIcon"))$("adviceIcon").textContent=a.icon;
  if($("adviceTitle"))$("adviceTitle").textContent=a.title;
  if($("adviceText"))$("adviceText").textContent=a.summary;
  if($("soilOut"))$("soilOut").textContent=state.moisture+"%";
  if($("tempOut"))$("tempOut").textContent=state.temp+"°C";
  if($("humidityOut"))$("humidityOut").textContent=state.humidity+"%";
  if($("rainOut"))$("rainOut").textContent=state.rain+" mm";
  if($("soil"))$("soil").value=state.moisture;
  if($("temp"))$("temp").value=state.temp;
  if($("humidity"))$("humidity").value=state.humidity;
  if($("rain"))$("rain").value=state.rain;
  if($("rainDetected"))$("rainDetected").value=state.rainDetected?"yes":"no";
  if($("gauge")){$("gauge").style.setProperty("--value",state.moisture+"%");$("gauge").style.setProperty("--val",state.moisture+"%");}
  if($("gaugeValue"))$("gaugeValue").textContent=state.moisture+"%";
  if($("gaugeLabel"))$("gaugeLabel").textContent=moistureLabel(state.moisture);
  if($("sensorStates"))$("sensorStates").innerHTML=[["Soil moisture",moistureLabel(state.moisture)+" ("+(state.dataSource||"SIMULATED")+")",state.moisture<25],["Air temperature",state.temp+"°C",state.temp>35],["Relative humidity",state.humidity+"%",state.humidity>80],["Rain condition",state.rainDetected?"Rain detected":state.rain+" mm forecast",state.rainDetected||state.rain>=10]].map(a=>`<div class="state"><span>${a[0]}</span><b class="${a[2]?"warn":""}">${a[1]}</b></div>`).join("");
  if($("irTitle"))$("irTitle").textContent=a.title;
  if($("irSummary"))$("irSummary").textContent=a.summary;
  if($("irMoisture"))$("irMoisture").textContent=state.moisture+"%";
  if($("irRain"))$("irRain").textContent=state.rain+" mm";
  if($("decision"))$("decision").textContent=a.decision;
  if($("decisionText"))$("decisionText").textContent=a.detail;
  if($("tipTitle"))$("tipTitle").textContent=state.moisture>60?"Check drainage":"Reduce runoff";
  if($("tipText"))$("tipText").textContent=state.moisture>60?"Check drainage and avoid extra watering until the soil condition is understood.":"Use controlled watering near roots where suitable. Avoid water running downhill; consider drip irrigation after local assessment.";
  if($("safetyTitle"))$("safetyTitle").textContent=state.rain>=20||state.rainDetected?"Check runoff":"Inspect slope";
  if($("safetyText"))$("safetyText").textContent=state.rain>=20||state.rainDetected?"Inspect for pooling, erosion channels and blocked drains after rain. Do not enter unstable slopes.":"Look for pooling, erosion channels and blocked drainage before watering.";
  checkIrrigationState();
  chart();
}

// ── Record ────────────────────────────────────────────────────────────────────
function record(){
  const d=new Date();
  const rec={time:d.toISOString(),timeLabel:d.toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"}),moisture:state.moisture,temp:state.temp,humidity:state.humidity,rain:state.rain,rainDetected:state.rainDetected,soilType:state.soilType,irrigationState:state.irrigationState,lat:state.lat,lon:state.lon,locationName:state.locationName};
  state.history.push(rec);
  if(state.history.length>100)state.history.shift();
  update();renderHistory();
}

// ── Sensor sliders ────────────────────────────────────────────────────────────
["soil","temp","humidity","rain"].forEach(id=>$(id).addEventListener("input",()=>{const val=$(id).value,map={soil:["soilOut","%"],temp:["tempOut","°C"],humidity:["humidityOut","%"],rain:["rainOut"," mm"]};$(map[id][0]).textContent=val+map[id][1];if(id==="soil"){$("gauge").style.setProperty("--value",val+"%");$("gaugeValue").textContent=val+"%";$("gaugeLabel").textContent=moistureLabel(+val)}}));
$("apply").onclick=()=>{state.moisture=+$("soil").value;state.temp=+$("temp").value;state.humidity=+$("humidity").value;state.rain=+$("rain").value;state.rainDetected=$("rainDetected").value==="yes";state.dataSource="MANUAL";if($("moistureSource"))$("moistureSource").textContent="MANUAL ENTRY";record();window.dispatchEvent(new CustomEvent("hillfarm-reading-saved",{detail:{source:"MANUAL"}}));toast("Manual/simulated readings applied and saved.")};
$("random").onclick=()=>{$("soil").value=Math.floor(8+Math.random()*78);$("temp").value=Math.floor(17+Math.random()*18);$("humidity").value=Math.floor(35+Math.random()*55);$("rain").value=[0,0,3,8,15,25,40][Math.floor(Math.random()*7)];$("rainDetected").value=Math.random()>.82?"yes":"no";["soil","temp","humidity","rain"].forEach(id=>$(id).dispatchEvent(new Event("input")));toast("Sample generated. Press Apply readings to save it.")};
$("reset").onclick=()=>{$("soil").value=61;$("temp").value=26;$("humidity").value=68;$("rain").value=65;$("rainDetected").value="no";["soil","temp","humidity","rain"].forEach(id=>$(id).dispatchEvent(new Event("input")));toast("Default values restored. Press Apply readings to save.")};

// ── Crops dataset ─────────────────────────────────────────────────────────────
const crops=[
  {id:"tea",name:"Tea (Camellia sinensis)",emoji:"🍃",desc:"Perennial deep-root crop suitable for contoured hill slopes. Requires high rainfall, humid climate and well-drained acidic soil.",regions:["tropical","cool"],soils:["loamy","volcanic"],rain:["high"],ph:[4.5,5.8],slopes:["gentle","moderate"],tag:"Acidic soil · Terraced",seasons:["Zaid"]},
  {id:"coffee",name:"Coffee (Arabica / Robusta)",emoji:"☕",desc:"Suited for shaded, warm humid hill tracts. Strong root network stabilizes moderate hillsides against erosion.",regions:["tropical"],soils:["loamy","volcanic"],rain:["high","medium"],ph:[5.0,6.5],slopes:["gentle","moderate"],tag:"Warm humid hills",seasons:["Zaid"]},
  {id:"cardamom",name:"Cardamom (True Cardamom)",emoji:"🌿",desc:"Thrives in humid tropical highland forest canopy. Requires high moisture, moderate slopes and humus-rich forest loam.",regions:["tropical"],soils:["loamy","volcanic"],rain:["high"],ph:[4.8,6.2],slopes:["gentle","moderate"],tag:"High humidity · Shade",seasons:["Kharif"]},
  {id:"pepper",name:"Black Pepper",emoji:"🌱",desc:"Climbing vine grown with shade/support trees. Requires humid air, moderate slope drainage and balanced organic soil.",regions:["tropical"],soils:["loamy","volcanic"],rain:["high","medium"],ph:[5.0,6.5],slopes:["gentle","moderate"],tag:"Humid conditions",seasons:["Zaid"]},
  {id:"apple",name:"Highland Apple",emoji:"🍎",desc:"Temperate fruit for cooler highlands with winter chill requirement. Requires well-drained gentle-to-moderate slopes.",regions:["cool","dry"],soils:["loamy"],rain:["medium","low"],ph:[5.5,7.0],slopes:["gentle","moderate"],tag:"Cool climate",seasons:["Rabi"]},
  {id:"ginger",name:"Ginger",emoji:"🫚",desc:"Valuable hill crop in friable soils; strictly restricted to gentle slopes (<15°) to avoid severe gully erosion during harvest.",regions:["tropical"],soils:["loamy","sandy"],rain:["high","medium"],ph:[5.5,6.8],slopes:["gentle"],tag:"Gentle slope only",seasons:["Kharif"]},
  {id:"turmeric",name:"Turmeric",emoji:"🟠",desc:"Rhizome crop needing loose, warm soil. High erosion risk on steep terrain; best suited for flat or gently contoured plots.",regions:["tropical"],soils:["loamy","volcanic"],rain:["high","medium"],ph:[5.2,7.2],slopes:["gentle"],tag:"Warm conditions",seasons:["Kharif"]},
  {id:"potato",name:"Hill Potato",emoji:"🥔",desc:"Cool season tuber. Susceptible to soil wash-out if planted on moderate-to-steep hillsides without reinforced terraces.",regions:["cool","dry"],soils:["loamy","sandy"],rain:["medium","low"],ph:[5.0,6.5],slopes:["gentle"],tag:"Cool season",seasons:["Rabi"]},
  {id:"millet",name:"Finger Millet (Ragi)",emoji:"🌾",desc:"Drought-tolerant hill cereal with fibrous soil-binding roots. Resilient to variable rainfall and dry hill terrain.",regions:["dry","cool","tropical"],soils:["loamy","sandy"],rain:["low","medium"],ph:[5.0,7.5],slopes:["gentle","moderate"],tag:"Drought resilient",seasons:["Kharif"]},
  {id:"beans",name:"Highland Beans / Pulses",emoji:"🫘",desc:"Nitrogen-fixing cover and food crop. Protects sloping soil from raindrop impact while enriching field nutrients.",regions:["cool","dry","tropical"],soils:["loamy","sandy"],rain:["low","medium"],ph:[5.5,7.5],slopes:["gentle","moderate"],tag:"Nitrogen fixing",seasons:["Kharif"]}
];

const datasetBounds={
  tea:{temp:[13,28],hum:[70,95],slopeMax:38,ph:[4.5,5.8]},
  coffee:{temp:[16,28],hum:[60,90],slopeMax:30,ph:[5.0,6.5]},
  cardamom:{temp:[12,24],hum:[75,98],slopeMax:32,ph:[4.8,6.2]},
  pepper:{temp:[18,34],hum:[70,95],slopeMax:28,ph:[5.0,6.5]},
  apple:{temp:[4,22],hum:[45,75],slopeMax:24,ph:[5.5,7.0]},
  ginger:{temp:[18,32],hum:[65,90],slopeMax:15,ph:[5.5,6.8]},
  turmeric:{temp:[20,35],hum:[60,90],slopeMax:16,ph:[5.2,7.2]},
  potato:{temp:[10,24],hum:[50,80],slopeMax:14,ph:[5.0,6.5]},
  millet:{temp:[18,36],hum:[30,65],slopeMax:25,ph:[5.0,7.5]},
  beans:{temp:[12,26],hum:[45,75],slopeMax:22,ph:[5.5,7.5]}
};

function recommend(){
  const region=$("region").value,soil=$("soilType").value,ph=+$("ph").value,rain=$("annualRain").value,slope=$("cropSlope").value,angle=+$("cropAngle").value;
  const angleClass=angle<10?"gentle":angle<25?"moderate":"steep";
  const effectiveSlope=angleClass==="steep"?"steep":(slope==="steep"?"steep":angleClass);
  const season=detectSeason();

  const result=crops.map(c=>{
    let score=0;
    const db=datasetBounds[c.id];
    if(c.regions.includes(region)) score+=3;
    if(c.soils.includes(soil)) score+=2;
    if(c.rain.includes(rain)) score+=2;
    if(ph>=c.ph[0]&&ph<=c.ph[1]) score+=2;
    if(c.slopes.includes(effectiveSlope)) score++;
    // Season bonus (FEATURE 4)
    if(c.seasons&&c.seasons.includes(season.name)) score+=3;
    if(db){
      if(state.temp>=db.temp[0]&&state.temp<=db.temp[1]) score+=2;
      else if(Math.abs(state.temp-(db.temp[0]+db.temp[1])/2)<=8) score+=1;
      if(state.humidity>=db.hum[0]&&state.humidity<=db.hum[1]) score+=2;
      if(angle>db.slopeMax){ score-=4; } else { score+=1; }
    }
    if(effectiveSlope==="steep") score-=2;
    if(angle>=35&&c.id!=="tea") score-=3;
    return {...c,score};
  }).sort((a,b)=>b.score-a.score).slice(0,3);

  $("cropSub").textContent=$("region").selectedOptions[0].text+" · "+$("soilType").selectedOptions[0].text+" soil · pH "+ph.toFixed(1)+" · "+angle+"° slope ("+angleClass+")";
  $("cropCount").textContent=result.length+" options";
  $("cropResults").innerHTML=result.map(c=>{
    const maxSlope=datasetBounds[c.id]?.slopeMax||30;
    const slopeWarning=angle>maxSlope?`<span class="tag ambertag" style="background:#fcebe8;color:#b23528">⚠ Exceeds safe slope (${maxSlope}°)</span>`:"";
    const seasonMatch=c.seasons&&c.seasons.includes(season.name)?`<span class="tag" style="background:#e8f5e9;color:#2e7d32">🌿 In-season</span>`:"";
    return `<article class="crop-card"><div class="crop-emoji">${c.emoji}</div><div><h3>${c.name}</h3><p>${c.desc}</p><div class="crop-meta"><span>Dataset Fit: ${c.score>=9?"Strong Match":c.score>=6?"Moderate Match":"Low Match"}</span><span>${c.tag}</span>${slopeWarning}${seasonMatch}</div></div></article>`;
  }).join("");

  renderSeasonBadge();
  renderLiveDataMatch(result[0]);
}
$("ph").oninput=()=>$("phOut").textContent=(+$("ph").value).toFixed(1);$("recommend").onclick=()=>{recommend();toast("Crop shortlist updated. Verify with local agricultural experts.")};

// ── Terrain ───────────────────────────────────────────────────────────────────
const guidance=[{icon:"⌁",title:"Contour cultivation",desc:"Where technically appropriate, align planting and conservation measures along the contour to slow surface runoff. Seek local advice on layout.",priority:"SITE ASSESSMENT"},{icon:"♧",title:"Maintain soil cover",desc:"Consider mulch, cover crops and retained vegetation to reduce raindrop impact and keep soil protected between crops.",priority:"HIGH VALUE PRACTICE"},{icon:"↘",title:"Runoff and drainage",desc:"Inspect existing drains and natural flow paths. Keep outlets stable and avoid redirecting water onto neighbouring land or unstable slopes.",priority:"INSPECT REGULARLY"},{icon:"▤",title:"Terracing needs expert design",desc:"Terraces can reduce slope length on suitable sites, but design depends on gradient, soil depth, rainfall and geology. Do not cut terraces based only on this app.",priority:"EXPERT INPUT"},{icon:"💧",title:"Water-efficient irrigation",desc:"If irrigation is needed and feasible, consider controlled delivery near the root zone and monitor for runoff. System design must fit crop and slope.",priority:"WATER MANAGEMENT"},{icon:"⚠",title:"Heavy-rain precautions",desc:"After intense rain, watch for new cracks, leaning trees, bulging ground, blocked drains or unusual seepage. Keep away from unstable slopes and contact local authorities if landslide risk is suspected.",priority:"SAFETY FIRST"}];
function renderTerrain(){let items=guidance.map(x=>({...x}));const slope=$("slopeProfile").value,angle=+$("terrainAngle").value,rain=$("terrainRain").value,cover=$("soilCover").value;const angleClass=angle<10?"gentle":angle<25?"moderate":"steep";const effectiveSlope=(slope==="steep"||angleClass==="steep")?"steep":angleClass;$("terrainAngleOut").textContent=angle+"°";if(effectiveSlope==="steep")items=items.map(x=>x.title.startsWith("Terracing")?{...x,priority:"VERY IMPORTANT — EXPERT ASSESSMENT"}:x);if(angle>=35)items=items.map(x=>x.title.startsWith("Terracing")?{...x,priority:"VERY STEEP — EXPERT ASSESSMENT"}:x);if(rain==="heavy")items=items.map(x=>x.title==="Runoff and drainage"?{...x,priority:"PRIORITY AFTER HEAVY RAIN"}:x);if(cover==="bare")items=items.map(x=>x.title==="Maintain soil cover"?{...x,priority:"PRIORITY — BARE SOIL EXPOSED"}:x);if(rain==="dry")items=items.map(x=>x.title==="Water-efficient irrigation"?{...x,priority:"CHECK WATER AVAILABILITY"}:x);$("guidance").innerHTML=items.map(x=>`<article class="guidance-card"><div class="guidance-icon">${x.icon}</div><h3>${x.title}</h3><p>${x.desc}</p><span class="priority">${x.priority}</span></article>`).join("")}
$("updateTerrain").onclick=()=>{renderTerrain();toast("Hillside guidance updated.")};["slopeProfile","terrainRain","soilCover","terrainAngle"].forEach(id=>$(id).addEventListener("change",renderTerrain));$("terrainAngle").addEventListener("input",renderTerrain);$("cropAngle").addEventListener("input",()=>{$("cropAngleOut").textContent=$("cropAngle").value+"°"});

// ── FEATURE 6: localStorage auto-logging ─────────────────────────────────────
const LS_KEY="hillfarm_log";
let lsHistory=[];

function loadLSHistory(){
  try{const raw=localStorage.getItem(LS_KEY);if(raw)lsHistory=JSON.parse(raw)||[];}catch(e){lsHistory=[];}
}

function saveLSHistory(){
  try{
    if(lsHistory.length>5000)lsHistory=lsHistory.slice(lsHistory.length-5000);
    localStorage.setItem(LS_KEY,JSON.stringify(lsHistory));
  }catch(e){}
}

function autoLog(){
  const d=new Date();
  const rec={time:d.toISOString(),timeLabel:d.toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"}),moisture:state.moisture,temp:state.temp,humidity:state.humidity,rain:state.rain,rainDetected:state.rainDetected,soilType:state.soilType,irrigationState:state.irrigationState,lat:state.lat,lon:state.lon,locationName:state.locationName};
  lsHistory.push(rec);
  saveLSHistory();
  renderHistory();
}

function startAutoLog(){
  loadLSHistory();
  setInterval(autoLog,120000);// every 2 minutes
}

function getMergedHistory(){
  // Merge session + localStorage, most recent first, deduplicate by time
  const all=[...state.history,...lsHistory];
  const seen=new Set();
  return all.filter(r=>{if(seen.has(r.time))return false;seen.add(r.time);return true;}).sort((a,b)=>new Date(b.time)-new Date(a.time)).slice(0,200);
}

function renderLSStats(){
  const el=$("lsStats");
  if(!el)return;
  const all=lsHistory;
  const kb=(JSON.stringify(all).length/1024).toFixed(1);
  let dateRange="—";
  if(all.length>=2){
    const first=new Date(all[0].time);
    const last=new Date(all[all.length-1].time);
    dateRange=first.toLocaleDateString("en-IN",{month:"short",year:"numeric"})+" – "+last.toLocaleDateString("en-IN",{month:"short",year:"numeric"});
  }
  el.innerHTML=`
    <div class="ls-stat-row"><span>Total logged entries:</span><b>${all.length}</b></div>
    <div class="ls-stat-row"><span>Date range:</span><b>${dateRange}</b></div>
    <div class="ls-stat-row"><span>Est. storage used:</span><b>${kb} KB</b></div>`;
}

// ── History rendering ─────────────────────────────────────────────────────────
function renderHistory(){
  const merged=getMergedHistory();
  $("historyCount").textContent=merged.length;
  $("avgMoisture").textContent=merged.length?Math.round(merged.reduce((s,r)=>s+r.moisture,0)/merged.length)+"%":"—";
  $("historyRows").innerHTML=merged.length?merged.map(r=>`<tr><td>${new Date(r.time).toLocaleString()}</td><td>${r.moisture}%</td><td>${r.temp}°C</td><td>${r.humidity}%</td><td>${r.rain} mm</td><td>${r.rainDetected?"Yes":"No"}</td><td><span class="tag">${moistureLabel(r.moisture)}</span></td></tr>`).join(""):`<tr><td colspan="7">No readings yet. Apply a sensor simulation to begin recording.</td></tr>`;
  renderLSStats();
  renderAlertLog();
}

// ── Export CSV functions ──────────────────────────────────────────────────────
function buildCSVRows(records){
  const rows=[["Timestamp","Soil moisture (%)","Temperature (C)","Humidity (%)","Rain forecast (mm)","Rain detected","Soil type","Irrigation state","Location"]];
  records.forEach(r=>rows.push([r.time,r.moisture,r.temp,r.humidity,r.rain,r.rainDetected?"Yes":"No",r.soilType||"",r.irrigationState||"",r.locationName||""]));
  return rows;
}

function downloadCSV(rows,filename){
  const csv=rows.map(row=>row.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(",")).join("\r\n");
  const blob=new Blob(["\ufeff"+csv],{type:"text/csv;charset=utf-8;"}),url=URL.createObjectURL(blob),a=document.createElement("a");
  a.href=url;a.download=filename;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);
  toast("CSV downloaded: "+filename);
}

function exportCSV(){
  const all=getMergedHistory();
  if(!all.length){toast("No readings to export yet.");return;}
  downloadCSV(buildCSVRows(all),"hillfarm-all-data.csv");
}

function exportThisMonth(){
  const now=new Date();
  const records=getMergedHistory().filter(r=>{const d=new Date(r.time);return d.getMonth()===now.getMonth()&&d.getFullYear()===now.getFullYear();});
  if(!records.length){toast("No records for this month.");return;}
  downloadCSV(buildCSVRows(records),"hillfarm-"+now.getFullYear()+"-"+(now.getMonth()+1)+".csv");
}

function exportThisYear(){
  const now=new Date();
  const records=getMergedHistory().filter(r=>new Date(r.time).getFullYear()===now.getFullYear());
  if(!records.length){toast("No records for this year.");return;}
  downloadCSV(buildCSVRows(records),"hillfarm-"+now.getFullYear()+".csv");
}

if($("export"))$("export").onclick=exportCSV;
if($("exportTop"))$("exportTop").onclick=exportCSV;
if($("clear"))$("clear").onclick=()=>{if(confirm("Clear session history?  (Persistent log kept)")){state.history=[];renderHistory();chart();toast("Session history cleared.")}};

const expMonthBtn=$("exportMonth");const expYearBtn=$("exportYear");const expAllBtn=$("exportAll");
if(expMonthBtn)expMonthBtn.onclick=exportThisMonth;
if(expYearBtn)expYearBtn.onclick=exportThisYear;
if(expAllBtn)expAllBtn.onclick=exportCSV;

// ── Weather / location search ─────────────────────────────────────────────────
async function loadWeather(){const place=$("location").value.trim();if(!place){toast("Enter a location name first.");return}const btn=$("refreshWeather")||$("weather");if(btn){btn.disabled=true;btn.textContent="Loading…";}try{const g=await fetch("https://geocoding-api.open-meteo.com/v1/search?name="+encodeURIComponent(place)+"&count=1&language=en&format=json");if(!g.ok)throw Error("Geocoding service unavailable");const gj=await g.json();if(!gj.results?.length)throw Error("Location not found. Try a nearby city or district.");const loc=gj.results[0];const d=await fetchForecast(loc.latitude,loc.longitude,1);state.temp=Math.round(d.current.temperature_2m);state.humidity=Math.round(d.current.relative_humidity_2m);state.rain=Math.round(d.daily.precipitation_sum?.[0]??d.current.precipitation??0);state.weatherSource="Live forecast";state.lat=loc.latitude;state.lon=loc.longitude;state.locationName=loc.name+(loc.admin1?", "+loc.admin1:"");if($("tempSource"))$("tempSource").textContent=`WEATHER API · ${loc.name}${loc.admin1?", "+loc.admin1:""}`;if($("rainSource"))$("rainSource").textContent="WEATHER API · Open-Meteo 24h";record();window.dispatchEvent(new CustomEvent("hillfarm-weather-updated",{detail:{loc,current:d.current,daily:d.daily}}));toast(`Weather updated for ${loc.name}. Soil moisture remains ${state.dataSource||"SIMULATED"}.`)}catch(e){toast(e.message||"Could not load weather. Check your connection.")}finally{if(btn){btn.disabled=false;btn.textContent="Update weather";}}}
if($("refreshWeather"))$("refreshWeather").onclick=loadWeather;
if($("weather"))$("weather").onclick=loadWeather;

// ── Hill locations / multi-location weather ───────────────────────────────────
const hillLocations=[
 {id:"coorg",name:"Coorg / Madikeri",region:"Karnataka, India",lat:12.4244,lon:75.7382},
 {id:"ooty",name:"Ooty",region:"Tamil Nadu, India",lat:11.4102,lon:76.6950},
 {id:"shimla",name:"Shimla",region:"Himachal Pradesh, India",lat:31.1048,lon:77.1734},
 {id:"darjeeling",name:"Darjeeling",region:"West Bengal, India",lat:27.0410,lon:88.2663}
];
let customHillLocation=null;
const weatherCodeText=code=>({0:"Clear sky",1:"Mainly clear",2:"Partly cloudy",3:"Overcast",45:"Fog",48:"Rime fog",51:"Light drizzle",53:"Drizzle",55:"Dense drizzle",56:"Freezing drizzle",57:"Heavy freezing drizzle",61:"Light rain",63:"Rain",65:"Heavy rain",66:"Freezing rain",67:"Heavy freezing rain",71:"Light snow",73:"Snow",75:"Heavy snow",77:"Snow grains",80:"Rain showers",81:"Rain showers",82:"Heavy rain showers",85:"Snow showers",86:"Heavy snow showers",95:"Thunderstorm",96:"Thunderstorm with hail",99:"Severe thunderstorm"})[code]||"Conditions variable";
const weatherEmoji=code=>code===0?"☀️":code<=3?"⛅":code<=48?"🌫️":code<=57?"🌦️":code<=67?"🌧️":code<=77?"❄️":code<=82?"🌧️":code<=86?"🌨️":"⛈️";
async function fetchForecast(lat,lon,days=5){const url=`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max&forecast_days=${days}&timezone=auto`;const response=await fetch(url);if(!response.ok)throw Error("Forecast service returned an error");return response.json()}
function renderHillWeather(loc,d){const days=d.daily.time.map((date,i)=>({date,code:d.daily.weather_code[i],max:Math.round(d.daily.temperature_2m_max[i]),min:Math.round(d.daily.temperature_2m_min[i]),rain:Number(d.daily.precipitation_sum[i]||0),chance:d.daily.precipitation_probability_max?.[i]}));const highRain=days.some(x=>x.rain>=20||(x.chance??0)>=70);const outlook=highRain?"Rain watch — inspect drainage and avoid unnecessary irrigation":days[0].rain>=5?"Rain possible — recheck soil after rainfall":"No heavy rainfall signal in the current forecast";return `<article class="panel hill-weather-card"><div class="weather-card-head"><div><small>${loc.region}</small><h2>${loc.name}</h2></div><span class="weather-current-icon">${weatherEmoji(d.current.weather_code)}</span></div><div class="weather-current"><strong>${Math.round(d.current.temperature_2m)}°C</strong><span>${weatherCodeText(d.current.weather_code)}</span></div><div class="weather-stats"><span>💧 <b>${Math.round(d.current.relative_humidity_2m)}%</b><small>Humidity</small></span><span>☂ <b>${Number(d.current.precipitation||0).toFixed(1)} mm</b><small>Current precip.</small></span><span>↗ <b>${Math.round(d.current.wind_speed_10m)} km/h</b><small>Wind</small></span></div><div class="weather-outlook ${highRain||days[0].rain>=5?'rain-watch':''}"><b>${highRain?'Rainfall watch':'Field outlook'}</b><p>${outlook}</p></div><div class="daily-forecast"><h3>5-day forecast</h3>${days.map(day=>`<div class="forecast-day"><span>${new Date(day.date+"T12:00:00").toLocaleDateString("en-IN",{weekday:"short",day:"numeric",month:"short"})}</span><span class="forecast-symbol">${weatherEmoji(day.code)}</span><span class="forecast-temps"><b>${day.max}°</b> / ${day.min}°</span><span class="forecast-rain">☂ ${day.rain.toFixed(1)} mm${day.chance!=null?` · ${day.chance}%`:""}</span></div>`).join("")}</div></article>`}
async function geocodeWeatherLocation(query){const url="https://geocoding-api.open-meteo.com/v1/search?name="+encodeURIComponent(query)+"&count=1&language=en&format=json";const response=await fetch(url);if(!response.ok)throw Error("Location search is unavailable right now.");const data=await response.json();if(!data.results?.length)throw Error("Location not found. Try another town or district name.");const hit=data.results[0];return {id:"custom",name:hit.name,region:[hit.admin1,hit.country].filter(Boolean).join(", "),lat:hit.latitude,lon:hit.longitude}}
async function loadHillForecasts(){const button=$("refreshHillWeather"),status=$("hillWeatherStatus"),grid=$("hillWeatherGrid"),select=$("hillLocationSelect");button.disabled=true;button.textContent="Loading…";let selected=select.value;let locations=selected==="all"?hillLocations:hillLocations.filter(loc=>loc.id===selected);if(selected==="custom"&&customHillLocation)locations=[customHillLocation];if(!locations.length)locations=hillLocations;status.innerHTML='<span>☁</span><div><b>Fetching live forecasts</b><p>Requesting current conditions and 5-day predictions for '+(selected==="all"?"four hill locations":"the selected location")+'.</p></div>';grid.innerHTML=locations.map(loc=>`<article class="panel weather-loading"><b>${loc.name}</b><p>Loading live weather…</p></article>`).join("");try{const results=await Promise.allSettled(locations.map(async loc=>({loc,data:await fetchForecast(loc.lat,loc.lon,5)})));let successes=0;grid.innerHTML=results.map((result,i)=>{if(result.status==="fulfilled"){successes++;return renderHillWeather(result.value.loc,result.value.data)}return `<article class="panel hill-weather-card"><h2>${locations[i].name}</h2><p class="weather-error">Could not load this forecast. Check your connection and refresh.</p></article>`}).join("");const now=new Date();$("weatherUpdated").textContent=`Last checked: ${now.toLocaleString()} · local times used for each location`;status.innerHTML=successes?`<span>✓</span><div><b>${successes} of ${locations.length} forecasts loaded</b><p>Live current conditions and 5-day outlook retrieved from Open-Meteo. Forecasts can change; use local official alerts for safety decisions.</p></div>`:`<span>!</span><div><b>Weather service unavailable</b><p>Connect to the internet and try refreshing. No forecast values are fabricated or substituted.</p></div>`}catch(e){status.innerHTML=`<span>!</span><div><b>Could not load forecast</b><p>${e.message}</p></div>`}finally{button.disabled=false;button.textContent=selected==="all"?"↻ Refresh all locations":"↻ Refresh forecast"}}
$("hillLocationSelect").addEventListener("change",()=>{if($("hillLocationSelect").value!=="custom")loadHillForecasts()});
$("refreshHillWeather").onclick=loadHillForecasts;
$("customWeatherForm").addEventListener("submit",async event=>{event.preventDefault();const input=$("customWeatherLocation"),search=$("searchCustomWeather"),query=input.value.trim();if(!query){toast("Enter a town, village or district name first.");return}search.disabled=true;search.textContent="Searching…";try{customHillLocation=await geocodeWeatherLocation(query);const select=$("hillLocationSelect");let option=select.querySelector('option[value="custom"]');if(!option){option=document.createElement("option");option.value="custom";select.appendChild(option)}option.textContent=customHillLocation.name+" — "+customHillLocation.region;select.value="custom";await loadHillForecasts()}catch(e){toast(e.message||"Could not find that location.")}finally{search.disabled=false;search.textContent="Search location"}});
window.addEventListener("online",()=>{if($("page-weatherForecast")?.classList.contains("active"))loadHillForecasts()});

// ── Hardware / Serial / WiFi ──────────────────────────────────────────────────
let serialPort=null;
let serialReader=null;
let wifiPollInterval=null;

function setHardwareMode(live,sourceLabel){
  const tag=$("hwStatusTag");
  state.dataSource = live ? "LIVE_HARDWARE" : "SIMULATED";
  if($("moistureSource"))$("moistureSource").textContent = live ? "LIVE HARDWARE ("+(sourceLabel||"ESP32")+")" : "SIMULATED";
  window.dispatchEvent(new CustomEvent("hillfarm-hw-mode",{detail:{live,sourceLabel}}));
  if(!tag)return;
  if(live){tag.textContent="LIVE: "+(sourceLabel||"USB SERIAL");tag.className="tag livetag";if($("btnDisconnectSerial"))$("btnDisconnectSerial").style.display="inline-flex";if($("btnConnectSerial"))$("btnConnectSerial").style.display="none";}
  else{tag.textContent="SIMULATION MODE";tag.className="tag ambertag";if($("btnDisconnectSerial"))$("btnDisconnectSerial").style.display="none";if($("btnConnectSerial"))$("btnConnectSerial").style.display="inline-flex";}
}

function processIncomingHardwareData(jsonStr){
  try{
    const data=JSON.parse(jsonStr.trim());let changed=false;
    if(typeof data.moisture==="number"&&!isNaN(data.moisture)){state.moisture=Math.min(100,Math.max(0,Math.round(data.moisture)));changed=true;}
    if(typeof data.temp==="number"&&!isNaN(data.temp)){state.temp=Math.round(data.temp*10)/10;changed=true;}
    if(typeof data.humidity==="number"&&!isNaN(data.humidity)){state.humidity=Math.min(100,Math.max(0,Math.round(data.humidity)));changed=true;}
    if(typeof data.rain==="number"&&!isNaN(data.rain)){state.rain=Math.round(data.rain);changed=true;}
    if(typeof data.rainDetected==="boolean"){state.rainDetected=data.rainDetected;changed=true;}
    if(changed){state.dataSource="LIVE_HARDWARE";const timeStr=new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit",second:"2-digit"});if($("hwStreamLog"))$("hwStreamLog").textContent=`[${timeStr}] LIVE_HARDWARE: Soil ${state.moisture}%, Temp ${state.temp}°C, Humidity ${state.humidity}%`;record();window.dispatchEvent(new CustomEvent("hillfarm-reading-saved",{detail:{source:"LIVE_HARDWARE",raw:data}}));}
  }catch(err){}
}

function parsePlainTextSensorData(line){
  const mMatch=line.match(/moist(?:ure)?[:=\s]+(\d+(?:\.\d+)?)/i);
  const tMatch=line.match(/temp(?:erature)?[:=\s]+(\d+(?:\.\d+)?)/i);
  const hMatch=line.match(/hum(?:idity)?[:=\s]+(\d+(?:\.\d+)?)/i);
  let changed=false;
  if(mMatch){state.moisture=Math.min(100,Math.max(0,Math.round(parseFloat(mMatch[1]))));changed=true;}
  if(tMatch){state.temp=Math.round(parseFloat(tMatch[1])*10)/10;changed=true;}
  if(hMatch){state.humidity=Math.min(100,Math.max(0,Math.round(parseFloat(hMatch[1]))));changed=true;}
  if(changed){const timeStr=new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit",second:"2-digit"});$("hwStreamLog").textContent=`[${timeStr}] Live Data: Soil: ${state.moisture}%, Temp: ${state.temp}°C, Hum: ${state.humidity}%`;record();}
}

async function connectSerial(){
  if(!("serial" in navigator)){toast("Web Serial is available on Chrome, Edge and Chromium browsers.");return;}
  const baudRate=parseInt($("hwBaudRate")?.value||"115200",10);
  try{
    serialPort=await navigator.serial.requestPort();
    await serialPort.open({baudRate});
    setHardwareMode(true,"USB ESP32 ("+baudRate+" baud)");
    toast(`Connected to Microcontroller at ${baudRate} baud.`);
    $("hwStreamLog").textContent=`[${new Date().toLocaleTimeString()}] Connected at ${baudRate} baud. Waiting for ESP32 serial data...`;
    const textDecoder=new TextDecoderStream();
    serialPort.readable.pipeTo(textDecoder.writable).catch(()=>{});
    const reader=textDecoder.readable.getReader();
    serialReader=reader;
    let buffer="";
    while(true){
      const{value,done}=await reader.read();
      if(done)break;
      buffer+=value;
      let lines=buffer.split("\n");buffer=lines.pop();
      for(const line of lines){const trimmed=line.trim();if(!trimmed)continue;const jsonMatch=trimmed.match(/\{.*?\}/);if(jsonMatch){processIncomingHardwareData(jsonMatch[0]);}else{$("hwStreamLog").textContent=`[${new Date().toLocaleTimeString()}] Raw: ${trimmed}`;parsePlainTextSensorData(trimmed);}}
    }
  }catch(err){if(err.name!=="NotFoundError"){toast("Serial error: "+err.message);}setHardwareMode(false);}
}

async function disconnectSerial(){
  if(serialReader){try{await serialReader.cancel();}catch(e){}serialReader=null;}
  if(serialPort){try{await serialPort.close();}catch(e){}serialPort=null;}
  if(wifiPollInterval){clearInterval(wifiPollInterval);wifiPollInterval=null;}
  setHardwareMode(false);$("hwStreamLog").textContent="Status: Disconnected. Returned to simulation mode.";toast("Hardware disconnected. Returned to simulation mode.");
}

function connectWifi(){
  const ip=$("espIpInput").value.trim();
  if(!ip){toast("Enter your ESP32 IP address (e.g. 192.168.1.100)");return;}
  if(wifiPollInterval)clearInterval(wifiPollInterval);
  setHardwareMode(true,"WiFi ("+ip+")");
  toast("Connecting to ESP32 at http://"+ip+"...");
  const fetchEndpoint=ip.startsWith("http")?ip:`http://${ip}/data`;
  async function poll(){
    try{const res=await fetch(fetchEndpoint,{mode:"cors"});if(!res.ok)throw Error("HTTP "+res.status);const data=await res.json();processIncomingHardwareData(JSON.stringify(data));}
    catch(e){$("hwStreamLog").textContent=`[${new Date().toLocaleTimeString()}] WiFi poll waiting: ${e.message}`;}
  }
  poll();wifiPollInterval=setInterval(poll,2500);
}

// ── Camera Slope Inclinometer ─────────────────────────────────────────────────
let cameraStream=null;
let cameraMode="phone";
let slopePoints=[];
let orientationHandler=null;
let currentSlopeAngle=15;
let isSlopeLocked=false;

function slopeCategoryText(deg){if(deg<10)return"Gentle Slope (0-9°)";if(deg<25)return"Moderate Slope (10-24°)";return"Steep Slope (25-60°)";}
function updateSlopeBadge(deg){currentSlopeAngle=Math.min(60,Math.max(0,Math.round(deg*10)/10));$("liveSlopeVal").textContent=currentSlopeAngle.toFixed(1)+"°";$("liveSlopeCategory").textContent=slopeCategoryText(currentSlopeAngle);}
async function openSlopeModal(){$("slopeModal").style.display="flex";isSlopeLocked=false;$("btnLockSlope").textContent="🔒 Lock Angle";setCameraMode("phone");await startCameraStream();}
function closeSlopeModal(){stopCameraStream();$("slopeModal").style.display="none";}
async function startCameraStream(){
  const video=$("slopeVideo");
  try{
    if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia){toast("Camera API requires localhost or HTTPS. (Visual sightline active).");initSlopeCanvas();return;}
    cameraStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"},width:{ideal:1280},height:{ideal:720}},audio:false});
    video.srcObject=cameraStream;video.play().catch(()=>{});video.onloadedmetadata=()=>initSlopeCanvas();initSlopeCanvas();
  }catch(err){toast("Camera: "+(err.message||"Using visual sightline"));initSlopeCanvas();}
}
function stopCameraStream(){if(cameraStream){cameraStream.getTracks().forEach(t=>t.stop());cameraStream=null;}if(orientationHandler){window.removeEventListener("deviceorientation",orientationHandler);orientationHandler=null;}}
function setCameraMode(mode){
  cameraMode=mode;$("btnPhoneMode").classList.toggle("active",mode==="phone");$("btnSightlineMode").classList.toggle("active",mode==="sightline");
  const canvas=$("slopeCanvas");if(!canvas)return;const ctx=canvas.getContext("2d");
  if(mode==="phone"){$("slopeInstructions").innerHTML="<strong>📱 Phone Inclinometer:</strong> Sight your camera parallel to the hill slope line or rest phone edge on the hillside ground. The pitch sensor calculates incline. Tap <b>Lock Angle</b> when aligned.";$("btnResetSlopePoints").style.display="none";$("btnLockSlope").style.display="inline-flex";slopePoints=[];ctx.clearRect(0,0,canvas.width,canvas.height);startInclinometer();}
  else{$("slopeInstructions").innerHTML="<strong>📐 2-Point Sightline:</strong> Tap/click Point 1 at the base of the slope, then Point 2 at the slope crest. The app calculates angle θ = arctan(Δy/Δx).";$("btnResetSlopePoints").style.display="inline-flex";$("btnLockSlope").style.display="none";if(orientationHandler){window.removeEventListener("deviceorientation",orientationHandler);orientationHandler=null;}drawSightline();}
}
function startInclinometer(){
  if(orientationHandler)window.removeEventListener("deviceorientation",orientationHandler);
  if(typeof DeviceOrientationEvent!=="undefined"&&typeof DeviceOrientationEvent.requestPermission==="function"){DeviceOrientationEvent.requestPermission().catch(()=>{});}
  orientationHandler=(event)=>{if(isSlopeLocked||cameraMode!=="phone")return;let pitch=0;if(event.beta!==null&&event.beta!==undefined){pitch=Math.abs(event.beta);if(pitch>90)pitch=180-pitch;}updateSlopeBadge(pitch);drawClinometerOverlay(pitch);};
  window.addEventListener("deviceorientation",orientationHandler);
}
function initSlopeCanvas(){const video=$("slopeVideo");const canvas=$("slopeCanvas");if(!canvas)return;canvas.width=video.videoWidth||video.clientWidth||480;canvas.height=video.videoHeight||video.clientHeight||300;if(cameraMode==="phone")drawClinometerOverlay(currentSlopeAngle);else drawSightline();}
function drawClinometerOverlay(angle){
  const canvas=$("slopeCanvas");if(!canvas)return;const ctx=canvas.getContext("2d");const w=canvas.width,h=canvas.height;ctx.clearRect(0,0,w,h);const cx=w/2,cy=h/2;const rad=(angle*Math.PI)/180;
  ctx.save();ctx.translate(cx,cy);ctx.rotate(-rad);ctx.strokeStyle="#57e389";ctx.lineWidth=3;ctx.shadowColor="#0008";ctx.shadowBlur=6;ctx.beginPath();ctx.moveTo(-w*0.42,0);ctx.lineTo(w*0.42,0);ctx.stroke();ctx.beginPath();ctx.moveTo(0,-18);ctx.lineTo(0,18);ctx.moveTo(-w*0.2,-10);ctx.lineTo(-w*0.2,10);ctx.moveTo(w*0.2,-10);ctx.lineTo(w*0.2,10);ctx.stroke();ctx.restore();
  ctx.fillStyle="#ffffff";ctx.font="bold 13px system-ui";ctx.textAlign="center";ctx.shadowColor="#000a";ctx.shadowBlur=4;ctx.fillText("ALIGN GUIDELINE WITH HILL PROFILE",cx,h-22);
}
function drawSightline(){
  const canvas=$("slopeCanvas");if(!canvas)return;const ctx=canvas.getContext("2d");const w=canvas.width,h=canvas.height;ctx.clearRect(0,0,w,h);
  if(slopePoints.length===0){ctx.fillStyle="#ffffff";ctx.font="bold 13px system-ui";ctx.textAlign="center";ctx.shadowColor="#000a";ctx.shadowBlur=4;ctx.fillText("Click / Tap Point 1 (Base of Hill Slope)",w/2,h/2);return;}
  const p1=slopePoints[0];ctx.fillStyle="#ffdd57";ctx.strokeStyle="#000";ctx.lineWidth=2;ctx.beginPath();ctx.arc(p1.x,p1.y,8,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle="#fff";ctx.font="11px system-ui";ctx.fillText("Point 1 (Base)",p1.x+12,p1.y-6);
  if(slopePoints.length===2){const p2=slopePoints[1];ctx.fillStyle="#57e389";ctx.beginPath();ctx.arc(p2.x,p2.y,8,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillText("Point 2 (Crest)",p2.x+12,p2.y-6);ctx.strokeStyle="#57e389";ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(p1.x,p1.y);ctx.lineTo(p2.x,p2.y);ctx.stroke();ctx.strokeStyle="#ffffff99";ctx.setLineDash([4,4]);ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(p1.x,p1.y);ctx.lineTo(p2.x,p1.y);ctx.lineTo(p2.x,p2.y);ctx.stroke();ctx.setLineDash([]);const dx=Math.abs(p2.x-p1.x);const dy=Math.abs(p2.y-p1.y);if(dx>0){const thetaDeg=(Math.atan(dy/dx)*180)/Math.PI;updateSlopeBadge(thetaDeg);}}
}
function handleCanvasClick(e){if(cameraMode!=="sightline")return;const canvas=$("slopeCanvas");const rect=canvas.getBoundingClientRect();const scaleX=canvas.width/rect.width;const scaleY=canvas.height/rect.height;const x=(e.clientX-rect.left)*scaleX;const y=(e.clientY-rect.top)*scaleY;if(slopePoints.length>=2)slopePoints=[];slopePoints.push({x,y});drawSightline();}
function applySlopeAngleToFarm(){const angle=Math.round(currentSlopeAngle);$("cropAngle").value=angle;$("terrainAngle").value=angle;$("cropAngleOut").textContent=angle+"°";$("terrainAngleOut").textContent=angle+"°";recommend();renderTerrain();closeSlopeModal();toast(`Slope angle updated to ${angle}° from camera calculation!`);}

// Attach slope/hardware listeners
$("btnConnectSerial")?.addEventListener("click",connectSerial);
$("btnDisconnectSerial")?.addEventListener("click",disconnectSerial);
$("btnToggleSimMode")?.addEventListener("click",disconnectSerial);
$("btnConnectWifi")?.addEventListener("click",connectWifi);
$("openCropSlopeCamera")?.addEventListener("click",openSlopeModal);
$("openTerrainSlopeCamera")?.addEventListener("click",openSlopeModal);
$("closeSlopeModal")?.addEventListener("click",closeSlopeModal);
$("btnPhoneMode")?.addEventListener("click",()=>setCameraMode("phone"));
$("btnSightlineMode")?.addEventListener("click",()=>setCameraMode("sightline"));
$("btnLockSlope")?.addEventListener("click",()=>{isSlopeLocked=!isSlopeLocked;$("btnLockSlope").textContent=isSlopeLocked?"🔓 Unlock":"🔒 Lock Angle";toast(isSlopeLocked?"Angle locked at "+currentSlopeAngle.toFixed(1)+"°":"Angle unlocked (tracking)");});
$("btnResetSlopePoints")?.addEventListener("click",()=>{slopePoints=[];drawSightline();});
$("btnApplySlope")?.addEventListener("click",applySlopeAngleToFarm);
$("slopeCanvas")?.addEventListener("click",handleCanvasClick);
$("slopeCanvas")?.addEventListener("touchstart",(e)=>{if(e.touches.length>0){const touch=e.touches[0];handleCanvasClick({clientX:touch.clientX,clientY:touch.clientY});}});

// ── FEATURE 5: Soil camera detection ─────────────────────────────────────────
let soilCameraStream=null;

async function openSoilCameraModal(){
  const modal=$("soilCameraModal");
  if(!modal)return;
  modal.style.display="flex";
  $("soilDetectedBadge").style.display="none";
  $("soilApplyBtn").style.display="none";
  const video=$("soilCameraVideo");
  try{
    soilCameraStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});
    video.srcObject=soilCameraStream;video.play().catch(()=>{});
  }catch(e){toast("Camera unavailable: "+e.message);}
}

function closeSoilCameraModal(){
  if(soilCameraStream){soilCameraStream.getTracks().forEach(t=>t.stop());soilCameraStream=null;}
  const modal=$("soilCameraModal");
  if(modal)modal.style.display="none";
}

function captureAndAnalyzeSoil(){
  const video=$("soilCameraVideo");
  const canvas=$("soilCameraCanvas");
  if(!canvas||!video)return;
  canvas.width=video.videoWidth||320;canvas.height=video.videoHeight||240;
  const ctx=canvas.getContext("2d");
  ctx.drawImage(video,0,0,canvas.width,canvas.height);
  // Sample center 100x100
  const cx=Math.floor(canvas.width/2)-50;
  const cy=Math.floor(canvas.height/2)-50;
  const imgData=ctx.getImageData(cx,cy,100,100);
  const data=imgData.data;
  let r=0,g=0,b=0,count=0;
  for(let i=0;i<data.length;i+=4){r+=data[i];g+=data[i+1];b+=data[i+2];count++;}
  r=Math.round(r/count);g=Math.round(g/count);b=Math.round(b/count);

  let soilLabel,soilValue;
  if(r>150&&g<100&&b<100){soilLabel="Red Laterite";soilValue="volcanic";}
  else if(r<100&&g<100&&b<100){soilLabel="Dark/Black Cotton";soilValue="clay";}
  else if(r>150&&g>120&&b<100){soilLabel="Sandy Brown";soilValue="sandy";}
  else{soilLabel="Grey Loam";soilValue="loamy";}

  const badge=$("soilDetectedBadge");
  if(badge){badge.textContent="🪨 Detected: "+soilLabel+" → "+soilValue;badge.style.display="inline-block";}
  const applyBtn=$("soilApplyBtn");
  if(applyBtn){applyBtn.style.display="inline-flex";applyBtn.onclick=()=>{$("soilType").value=soilValue;state.soilType=soilValue;closeSoilCameraModal();toast("Soil type set to: "+soilLabel+" ("+soilValue+")");recommend();};}
}

$("openSoilCamera")?.addEventListener("click",openSoilCameraModal);
$("closeSoilCameraModal")?.addEventListener("click",closeSoilCameraModal);
$("soilCaptureBtn")?.addEventListener("click",captureAndAnalyzeSoil);
$("soilType")?.addEventListener("change",()=>{state.soilType=$("soilType").value;});

// ── Init ──────────────────────────────────────────────────────────────────────
state.dataSource = state.dataSource || "SIMULATED";
$("cropAngleOut").textContent=$("cropAngle").value+"°";
$("terrainAngleOut").textContent=$("terrainAngle").value+"°";
state.history.push({time:new Date().toISOString(),timeLabel:"Now",moisture:state.moisture,temp:state.temp,humidity:state.humidity,rain:state.rain,rainDetected:state.rainDetected,soilType:state.soilType,irrigationState:state.irrigationState,lat:state.lat,lon:state.lon,locationName:state.locationName});
window.hillFarm = { state, update, toast, setPage, recommend, renderTerrain, renderHistory, checkIrrigationState, setHardwareMode, loadWeather };
update();recommend();renderTerrain();renderHistory();renderSeasonBadge();
addEventListener("resize",chart);
loadHillForecasts();
startAutoLog();
checkIrrigationState();
})();
