const workflows = {
  Scams: ["Paste the offer without personal details","Number of warning signs",
    "Find the employer’s official website independently and confirm the vacancy with HR.",
    "Ask the campus placement office to verify the recruiter and vacancy.","Employer verified or fraud confirmed"],
  Employment: ["Role and skills you have","Applications sent",
    "Compare the vacancy with your CV. Add a project demonstrating one missing skill.",
    "Ask a placement adviser to match your skills to a verified opening.","Interview received"],
  Education: ["Topic you struggle with","Last quiz score (%)",
    "Explain the topic from memory, check your notes and retry tomorrow.",
    "Work through a solved example, then solve a similar problem independently.","Next quiz score improved"],
  Food: ["Meal, location and pickup time","Surplus meals",
    "Ask a local food recovery partner to confirm pickup with the kitchen.",
    "Ask the kitchen to reduce the next batch using today’s surplus count.","Meals saved"],
  Civic: ["Location and infrastructure issue","Days unresolved",
    "Submit the location and photo to local public works and record the ticket.",
    "Ask the campus facilities desk to identify the owner and escalate the report.","Repair confirmed"],
  Energy: ["Building and equipment","Daily consumption (kWh)",
    "Ask facilities to review operating hours against occupancy.",
    "Ask facilities to compare overnight meter readings and inspect idle equipment.","Usage fell on comparable days"],
  Accessibility: ["Task and barrier","Failed attempts",
    "Send the steps to reproduce the barrier to the service owner and request a retest.",
    "Ask accessibility support for an accessible way to complete the task.","User completed the task"],
  Research: ["Research question","Papers already reviewed",
    "Search OpenAlex for a recent systematic review and check its inclusion criteria.",
    "Search Google Scholar for a primary study and check its methods against your question.","Evidence applied"]
}
function rank(records, area) {
  const past = records.filter(c => c.area === area)
  const stats = [2,3].map(action => {
    const results = past.filter(c => c.action === action && c.success !== undefined)
    const wins = results.filter(c => c.success).length
    return {action, wins, total:results.length, score:(wins+1)/(results.length+2)}
  })
  const explore = past.length % 5 === 4
  const best = stats.slice().sort((a,b) => explore ? a.total-b.total : b.score-a.score)[0]
  return {stats, action:best.action}
}
function warnings(message) {
  return message.match(/\b(?:otp|upi pin|registration fee|advance payment|deposit|urgent|guaranteed income|processing fee)\b/gi) || []
}
