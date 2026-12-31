if (!location.hostname.endsWith("github.io")) {
  const chat = document.getElementById("conversation")
  const statusLine = document.getElementById("engine")
  const log = document.getElementById("messages")
  const question = document.getElementById("question")
  const ask = document.getElementById("ask")
  const clear = document.getElementById("clear")
  const model = document.getElementById('model')
  let engine
  let history = []
  const preferences = new Map()
  function responseStyle(text) {
    const category = /how|steps|build|fix|create/i.test(text) ? "task" : "question"
    if (!preferences.has(category)) preferences.set(category, [[1,2],[1,2]])
    const scores = preferences.get(category)
    const ratio = pair => pair[0]/pair[1]
    const choice = Math.random()<0.15 ? Math.floor(Math.random()*2) : Number(ratio(scores[1])>ratio(scores[0]))
    return {stats:scores[choice],prompt:choice?"Give an explanation with a concrete example.":"Start with a direct short answer."}
  }
  function feedback(style) {
    const row = document.createElement("div")
    for (const label of ["Helpful","Try another style"]) {
      const button = document.createElement("button")
      button.type = "button"
      button.textContent = label
      button.onclick = () => {
        style.stats[1]++
        if (label==="Helpful") style.stats[0]++
        row.textContent = "Feedback saved for this chat."
      }
      row.append(button)
    }
    log.append(row)
    log.scrollTop = log.scrollHeight
  }
  function display(label, text) {
    const line = document.createElement("p")
    const name = document.createElement("strong")
    name.textContent = label
    const body = document.createElement("span")
    body.textContent = text
    line.append(name, document.createElement("br"), body)
    log.append(line)
    return body
  }
  async function loadEngine() {
    if (!navigator.gpu || !await navigator.gpu.requestAdapter()) {
      throw Error("WebGPU unavailable. Try a WebGPU-enabled browser with hardware acceleration.")
    }
    const response = await fetch("https://cdn.jsdelivr.net/npm/@mlc-ai/web-llm@0.2.79/lib/index.js", {
      integrity:"sha384-Q87isGB7ZT92VY/3jVjbljfb+jCqppV/NzJNhkw8CZ6Z5xLc00P13EpAfPpco3Cv"
    })
    const url = URL.createObjectURL(new Blob([await response.arrayBuffer()],{type:"text/javascript"}))
    try {
      const runtime = await import(url)
      return await runtime.CreateMLCEngine("Qwen2.5-"+model.value+"-Instruct-q4f32_1-MLC",{
        initProgressCallback: progress => {statusLine.textContent = progress.text}
      })
    } finally {
      URL.revokeObjectURL(url)
    }
  }
  chat.onsubmit = async event => {
    event.preventDefault()
    const text = question.value.trim()
    if (!text || ask.disabled) return
    model.disabled = ask.disabled = clear.disabled = true
    question.readOnly = true
    statusLine.textContent = "Preparing local response…"
    try {
      engine ??= await loadEngine()
      const message = {role:"user",content:text}
      const style = responseStyle(text)
      const messages = [{role:"system",content:"Give accurate and concise answers. Ask for missing details. Never claim to have executed external actions. "+style.prompt},...history.slice(-4).map(m=>({...m,content:m.content.slice(0,350)})),message]
      const stream = await engine.chat.completions.create({messages,stream:true,max_tokens:480,temperature:0.4})
      display("You",text)
      const output = display("Common Ground","")
      for await (const chunk of stream) {
        output.textContent += chunk.choices[0]?.delta?.content || ""
        log.scrollTop = log.scrollHeight
      }
      feedback(style)
      history.push(message,{role:"assistant",content:output.textContent})
      question.value = ""
      ask.textContent = "Send"
      statusLine.textContent = "Qwen2.5 "+model.value+" · Local session · Recent context only"
    } catch(error) {
      console.error(error)
      statusLine.textContent = error.message.startsWith("WebGPU") ? error.message : "Local chat failed. Check connectivity and GPU memory, then retry."
    } finally {
      model.disabled = ask.disabled = clear.disabled = false
      question.readOnly = false
    }
  }
  model.onchange = async () => {
    const previous = engine
    engine = undefined
    ask.disabled = true
    try {
      await previous?.unload()
    } finally {
      statusLine.textContent = "Next message loads Qwen2.5 "+model.value+". Larger models may require several GB."
      ask.disabled = false
      ask.textContent = "Load model and chat"
    }
  }
  clear.onclick = () => {
    preferences.clear()
    history = []
    log.replaceChildren()
    question.value = ""
    engine?.resetChat()
  }
  document.getElementById("transfer").onclick = () => {
    const details = document.getElementById("details")
    const text = question.value.trim() || history.at(-2)?.content
    if (!text || (details.value && !confirm("Replace the existing case draft?"))) return
    details.value = text
    details.focus()
  }
}
