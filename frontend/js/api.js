async function sendQuestion(question, history) {
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history }),
  });

  if (!response.ok) {
    throw new Error("The policy service failed. Try again.");
  }

  return response.json();
}
