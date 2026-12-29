# What the AI wrote, one mistake, and how I found it

The AI wrote a small policy chatbot for Hire Wings Ltd. Policy files are split into chunks, BM25 and cosine search find the closest chunks, and Groq answers only from those chunks. If retrieval looks weak, the bot skips the model and replies: `This is not in the company policy.`

The mistake was that every message went through that policy path, including a greeting. The first chat page had no small-talk handling. I opened the page and typed `Hi`, then `Hello How are you`. Both times the bot answered `This is not in the company policy.` A greeting is not a missing leave rule. The retriever had nothing useful to match, the weak-retrieval check treated that as “not in the policy,” and the user never got a normal hello.

I found this by using the chat page, not by reading the code first. Policy questions such as annual leave still worked, and pet insurance was correctly refused. The greeting was the case that showed the refusal rule was too broad. After that I added a small-talk check so greetings skip retrieval and get a short conversational reply, while real policy questions still go through BM25, cosine, and the refusal path.
