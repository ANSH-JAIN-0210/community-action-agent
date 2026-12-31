const get = id => document.getElementById(id)
const key = "community-cases-v1"
let records = JSON.parse(localStorage.getItem(key) || "[]")
const area = get("area")
for (const name of Object.keys(workflows)) area.add(new Option(name))
function save(next) {
  try { localStorage.setItem(key, JSON.stringify(next)) }
  catch { alert("Browser storage unavailable. Case could not be saved."); return false }
  records = next
  render()
  return true
}
function render() {
  const workflow = workflows[area.value]
  get("prompt").textContent = workflow[0]
  get("metric").textContent = workflow[1]
  get("number").max = area.value === "Education" ? "100" : ""
  get("history").replaceChildren()
  for (const stat of rank(records,area.value).stats) {
    const line = document.createElement("p")
    line.textContent = workflow[stat.action]+" · "+stat.wins+"/"+stat.total+" successful"
    get("history").append(line)
  }
  const list = get("cases")
  list.replaceChildren()
  if (!records.length) list.textContent = "Your first case will appear here."
  for (const record of records) {
    const card = document.createElement("article")
    const flow = workflows[record.area]
    function show(tag,value) {
      const element = document.createElement(tag)
      element.textContent = value
      card.append(element)
    }
    show("h3",record.area+" · "+record.date)
    show("div",record.details)
    show("small",flow[1]+" — "+record.number)
    if (record.area === "Scams") {
      const flags = warnings(record.details)
      show("p",flags.length ? "Check these phrases — "+flags.join(", ") : "Verify the sender independently.")
      show("div","Keep PINs and codes private. Avoid upfront payments.")
    }
    show("output",flow[record.action])
    show("strong",flow[4])
    if (record.success === undefined) {
      const controls = document.createElement("div")
      for (const success of [true,false]) {
        const button = document.createElement("button")
        button.textContent = success ? "Achieved" : "Unresolved"
        button.onclick = () => save(records.map(item => item === record ? {...item,success} : item))
        controls.append(button)
      }
      card.append(controls)
    } else show("p",record.success ? "Achieved" : "Unresolved")
    list.append(card)
  }
}
area.onchange = render
get("report").onsubmit = event => {
  event.preventDefault()
  const details = get("details").value.trim()
  if (!details) return
  const name = area.value
  const record = {area:name,details,number:get("number").value,date:new Date().toLocaleDateString(),action:rank(records,name).action}
  if (save([record,...records])) {
    get("details").value = ""
    get("number").value = ""
    get("cases").scrollIntoView()
  }
}
render()
