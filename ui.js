const get = id => document.getElementById(id)
if(location.hostname.endsWith("github.io")){
  document.querySelector("main").replaceChildren()
  document.querySelector("h1").textContent="Community agent"
  const link=document.createElement("a")
  link.href="https://common-ground-agent.onrender.com/"
  link.textContent="Open the shared agent"
  document.querySelector("main").append(link)
}else{
const token = localStorage.agentToken || Array.from(crypto.getRandomValues(new Uint8Array(32)),n=>n.toString(16).padStart(2,"0")).join("")
localStorage.agentToken=token
let records=[], stats=[]
const area=get("area")
for(const name of Object.keys(workflows)) area.add(new Option(name))
let busy=false
async function sync(path="/api/cases",body){
  if(busy)return false
  busy=true
  try{
    const options={headers:{Authorization:token,"Content-Type":"application/json"}}
    if(body){options.method="POST";options.body=JSON.stringify(body)}
    let response=await fetch(path,options)
    if(!response.ok){
      const failure=await response.json()
      get("status").textContent=failure.error||"Unable to save"
      return false
    }
    if(path.includes("outcome")) response=await fetch("/api/cases",{headers:options.headers})
    const data=await response.json()
    records=data.records
    stats=data.stats
    render()
    get("status").textContent="Connected"
    return true
  }catch{
    get("status").textContent="Could not sync. Check connection and refresh."
    return false
  }finally{busy=false}
}
function render(){
  const flow=workflows[area.value]
  get("prompt").textContent=flow[0]
  get("metric").textContent=flow[1]
  get("number").max=area.value==="Education"?"100":""
  get("history").replaceChildren()
  for(const row of stats.filter(r=>r.area===area.value)){
    const line=document.createElement("p")
    line.textContent=flow[row.action]+" · "+row.samples+" shared outcomes"
    get("history").append(line)
  }
  const list=get("cases")
  list.replaceChildren()
  for(const record of records){
    const card=document.createElement("article")
    const workflow=workflows[record.area]
    function show(tag,value){
      const node=document.createElement(tag)
      node.textContent=value
      card.append(node)
    }
    show("h3",record.area+" · "+new Date(record.created).toLocaleDateString())
    show("div",record.details)
    show("small",workflow[1]+" — "+record.amount)
    show("output",workflow[record.action])
    show("p",record.result||"Action queued")
    if(record.recipient)show("p",record.recipient+" · "+(record.mail_status||"Email queued"))
    if(record.area==="Research"){
      const link=document.createElement("a")
      link.href="https://scholar.google.com/scholar?q="+encodeURIComponent(record.details)
      link.textContent="Search Google Scholar"
      card.append(link)
    }
    if(record.success===null){
      if(record.stage>1)show("h3","Follow-up "+(record.stage-1)+" of 3")
      show("p",workflow[4]+"?")
      for(const success of [true,false]){
        const button=document.createElement("button")
        button.textContent=success?"Achieved":"Unresolved"
        button.onclick=()=>sync("/api/outcome/"+record.id,{success})
        card.append(button)
      }
    }else show("p",record.success?"Achieved":"Unresolved")
    list.append(card)
  }
}
area.onchange=render
get("report").onsubmit=async event=>{
  event.preventDefault()
  const details=get("details").value.trim()
  if(details && await sync("/api/cases",{details,area:area.value,number:get("number").value,recipient:get("recipient").value,consent:get("consent").checked})){
    get("recipient").value=""
    get("consent").checked=false
    get("details").value=""
    get("number").value=""
  }
}
render()
sync()
setInterval(()=>sync(),15000)
}
