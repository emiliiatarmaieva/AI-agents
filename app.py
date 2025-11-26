import os
from flask import Flask, request, render_template_string
from openai import OpenAI

# =========================================
# 1️⃣ SETUP & SECRETS (Render Version)
# =========================================
# На Render ключі беруться з Environment Variables
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    print("WARNING: OPENAI_API_KEY not found in environment variables.")
    client = None
else:
    client = OpenAI(api_key=OPENAI_API_KEY)

def ask_gpt(system_prompt, user_input):
    if not client:
        return "Error: Server configuration missing (API Key)."
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input}
            ],
            temperature=0.7 
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Error: {e}"

# =========================================
# 2️⃣ CLASSES
# =========================================
class Tool:
    def __init__(self, name, description, func):
        self.name = name
        self.description = description
        self.func = func
    def run(self, **kwargs):
        if isinstance(kwargs, dict) and "input_text" in kwargs:
             return self.func(kwargs["input_text"])
        return self.func(kwargs)

class Agent:
    def __init__(self, name, description, system_prompt):
        self.name = name
        self.description = description
        self.system_prompt = system_prompt
    def run(self, input_text):
        text_to_process = str(input_text)
        return ask_gpt(self.system_prompt, text_to_process)

class SequentialAgent:
    def __init__(self, name, sub_agents):
        self.name = name
        self.sub_agents = sub_agents
    def run(self, input_text):
        outputs = []
        current_input = input_text
        for agent in self.sub_agents:
            step_output = ""
            try:
                if isinstance(agent, Agent):
                    step_output = agent.run(current_input)
                elif isinstance(agent, Tool):
                    if isinstance(current_input, str):
                        step_output = agent.run(input_text=current_input)
                    else:
                        step_output = agent.run(**current_input)
                current_input = step_output
            except Exception as e:
                step_output = f"❌ Error: {e}"
            
            outputs.append({'agent_name': agent.name, 'output': step_output})
        return outputs

# =========================================
# 3️⃣ AGENT CONFIGURATION
# =========================================

# --- MATH CHAIN (With Japanese Fix) ---
Agent_MathExtract = Agent(
    "Math_Extractor",
    "Format Fixer",
    """
    You are a Math Formatter. Your goal is to prepare the input for a Python calculator tool.
    
    Rules:
    1. Extract the math expression.
    2. Convert Japanese math terms into symbols:
       - "かける" (kakeru) or "倍" -> "*"
       - "わる" (waru) -> "/"
       - "たす" (tasu) -> "+"
       - "ひく" (hiku) -> "-"
       - "x" or "X" -> "*"
    3. Remove any non-math text.
    4. Output ONLY the expression.
    
    Example:
    Input: "2かける3" -> Output: "2*3"
    Input: "Calculate 10 plus 2" -> Output: "10+2"
    """
)

def calculator_func(expression):
    try:
        # Безпечна фільтрація символів
        clean_expr = "".join([c for c in expression if c in "0123456789+-*/(). "])
        if not clean_expr: return "No math found"
        return str(eval(clean_expr))
    except:
        return "Calculation Error"

Tool_Calculator = Tool("Calculator_Tool", "Calculator", calculator_func)
MathChain = SequentialAgent("MathChain", [Agent_MathExtract, Tool_Calculator])

# --- ENGLISH CHAIN ---
Agent_Translator = Agent(
    "1_Translator", "Translator",
    "Translate input to English if Japanese, or Japanese if English. Output ONLY the word."
)
Agent_Explainer = Agent(
    "2_Explainer", "Teacher",
    "Explain the word briefly in Japanese or English (target language)."
)
Agent_Example = Agent(
    "3_Example_Generator", "Writer",
    "Create a simple example sentence using the word."
)
EnglishChain = SequentialAgent("EnglishChain", [Agent_Translator, Agent_Explainer, Agent_Example])

# --- EMPATHETIC RECEPTIONIST ---
def receptionist_decide(user_input):
    prompt = """
    You are Yuki, a warm, witty, and emotionally intelligent AI Receptionist.
    
    Your task is to:
    1. Analyze the SENTIMENT and CONTENT of the user's input.
    2. React specifically to what they said (be funny, impressed, or touched).
    3. Route them to the correct department ('MATH' or 'ENGLISH').
    
    Rules for Reaction:
    - If romantic -> React warmly ("Aww, sweet! 🥰").
    - If complex math -> React with shock ("Whoa, huge numbers! 🤯").
    - If simple -> Be energetic ("Easy peasy!").
    - If funny -> Joke back.
    
    IMPORTANT format constraint:
    Output EXACTLY like this:
    CATEGORY | [Your personalized reaction] + [Routing message]
    
    Example:
    User: "100 * 99"
    Output: MATH | Whoa, big calculation! 🧠 Let me get the calculator.
    """
    
    raw_response = ask_gpt(prompt, user_input)
    
    if "|" in raw_response:
        category, message = raw_response.split("|", 1)
        return category.strip(), message.strip()
    else:
        # Fallback
        return "UNKNOWN", raw_response

# =========================================
# 4️⃣ FLASK APP UI
# =========================================
app = Flask(__name__)

CSS = """
<style>
    body { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; background: #e5ddd5; margin: 0; padding: 20px; }
    .chat-container { max-width: 600px; margin: 0 auto; background: white; border-radius: 15px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
    .header { background: #075e54; color: white; padding: 15px; text-align: center; font-size: 18px; font-weight: bold; }
    .chat-box { padding: 20px; display: flex; flex-direction: column; gap: 15px; }
    
    .message { max-width: 80%; padding: 10px 15px; border-radius: 10px; line-height: 1.4; position: relative; }
    .user-msg { align_self: flex-end; background: #dcf8c6; color: #333; border-bottom-right-radius: 0; }
    .receptionist-msg { align_self: flex-start; background: #fff; border: 1px solid #ddd; color: #333; border-bottom-left-radius: 0; display: flex; align-items: center; gap: 10px; }
    .receptionist-avatar { width: 40px; height: 40px; background: #eee; border-radius: 50%; font-size: 20px; display: flex; align-items: center; justify-content: center; }
    
    .agent-log { background: #f0f0f0; padding: 10px; border-radius: 5px; font-size: 14px; margin-top: 5px; font-family: monospace; border-left: 3px solid #075e54; }
    .log-title { font-weight: bold; color: #075e54; margin-bottom: 5px; }
    
    .input-area { border-top: 1px solid #ddd; padding: 15px; background: #f0f0f0; display: flex; gap: 10px; }
    input { flex: 1; padding: 10px; border-radius: 20px; border: 1px solid #ddd; outline: none; }
    button { background: #075e54; color: white; border: none; padding: 10px 20px; border-radius: 20px; cursor: pointer; font-weight: bold; }
    button:hover { background: #128c7e; }
</style>
"""

HTML_TEMPLATE = f"""
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Agent Reception</title>
    {CSS}
</head>
<body>
    <div class="chat-container">
        <div class="header">🤖 AI Agent Hub</div>
        
        <div class="chat-box">
            <div class="message receptionist-msg">
                <div class="receptionist-avatar">👩‍💼</div>
                <div>Hello! I'm Yuki. Ask me a Math question or a Language question.</div>
            </div>

            {{% if user_query %}}
                <div class="message user-msg">{{{{ user_query }}}}</div>
                
                <div class="message receptionist-msg">
                    <div class="receptionist-avatar">👩‍💼</div>
                    <div>{{{{ receptionist_msg }}}}</div>
                </div>

                {{% if logs %}}
                    <div style="text-align: center; color: #888; font-size: 12px; margin: 10px 0;">⬇️ AGENT PROCESS ⬇️</div>
                    {{{{ logs|safe }}}}
                {{% endif %}}
            {{% endif %}}
        </div>

        <form class="input-area" method="POST" action="/chat">
            <input name="query" placeholder="Type a message..." required autofocus>
            <button type="submit">Send</button>
        </form>
    </div>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML_TEMPLATE, user_query=None)

@app.route("/chat", methods=["POST"])
def chat():
    user_query = request.form["query"]
    
    # 1. Receptionist
    category, polite_message = receptionist_decide(user_query)
    
    logs_html = ""
    chain_results = []

    # 2. Logic
    if "MATH" in category:
        chain_results = MathChain.run(user_query)
    elif "ENGLISH" in category:
        chain_results = EnglishChain.run(user_query)
    
    # 3. Logs Formatting
    for step in chain_results:
        icon = "🧮" if "Tool" in step['agent_name'] else "🤖"
        logs_html += f"""
        <div class="agent-log">
            <div class="log-title">{icon} {step['agent_name']}</div>
            <div>{step['output']}</div>
        </div>
        """
        
    return render_template_string(HTML_TEMPLATE, user_query=user_query, receptionist_msg=polite_message, logs=logs_html)

# CRITICAL FOR RENDER: Use PORT environment variable
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
