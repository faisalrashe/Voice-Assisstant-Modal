import os
import json
from groq import Groq
from dotenv import load_dotenv
import pyttsx3 as pt
import speech_recognition as sr


def speak(text):
    engine = pt.init()
    engine.say(str(text))
    engine.runAndWait()

def listen():
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source=source)
        print("Listening....")
        audio = recognizer.listen(source=source)

    
    try:
        text = recognizer.recognize_google(audio)
        print(text)
        return text
    except sr.UnknownValueError:
        speak("I did not get that..")
        return 0
    
load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def _extract_json_block(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


class ProductAgent:
    def __init__(self):
        self.message = []
        self.state = {
            "category": None,
            "purpose": None,
            "features": [],
            "budget": None,
            "brand": None
        }

    # ---------------- INITIAL MESSAGE ----------------
    def start(self):
        speak("Its an AI Agent, What Products you Looking for")
        return "What are you looking for?"

    # ---------------- ASK AI ----------------
    def process(self, user_input):
        self.message.append({"role":"user",
                             "content":user_input})
        system_prompt = f"""
You are a smart product requirement extraction assistant.

Extract info from user input and update missing fields.

Current state:
{json.dumps(self.state, indent=2)}

Return ONLY valid JSON:
{{
  "extracted": {{
    "category": "",
    "purpose": "",
    "features": [],
    "budget": "",
    "brand": ""
  }},
  "next_question": "",
  "done": true/false
}}
"""

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt}] + self.message
            ,
            temperature=0.3
        )

        reply = response.choices[0].message.content

        try:
            parsed_reply = _extract_json_block(reply)
            data = json.loads(parsed_reply)
            self.message.append({"role":"assistant",
                             "content":data.get("next_question", "")})
        except json.JSONDecodeError:
            return {"error": "AI response invalid JSON", "raw": reply}

        # ---------------- UPDATE STATE ----------------
        extracted = data.get("extracted", {})

        for key in self.state:
            if extracted.get(key):
                self.state[key] = extracted[key]

        # ---------------- CHECK COMPLETION ----------------
        if data.get("done") or (
            self.state["category"] and
            self.state["purpose"] and
            self.state["budget"]
        ):
            return {
                "status": "complete",
                "filters": self.state
            }

        return {
            "status": "incomplete",
            "question": data.get("next_question", "Tell me more about your requirement")
        }



def finding_product(user_data , product):
    match_products = []
    
    for p in product:
        if user_data.get('category') and user_data['category'] != p["category"]:
            continue
        if user_data.get('purpose') and user_data['purpose'] != p["purpose"]:
            continue
        if user_data.get('budget') and int(user_data['budget']) <= p["price"]:
            continue
        if user_data.get('brand') and user_data['brand'] >= p["brand"]:
            continue
        
        match_products.append(p)
    return match_products
# ---------------- MAIN LOOP (IMPORTANT PART) ----------------
if __name__ == "__main__":
    bot = ProductAgent()

    print("\n🛒 AI Product Assistant Started\n")
    print(bot.start())

    while True:
        user_input = listen()
        
        with open("data.json", "r") as f:
            PRODUCTS = json.load(f)

        if user_input.lower() == "exit":
            print("Session ended.")
            break

        result = bot.process(user_input)
        
        # print(result)

        if result.get("status") == "complete":
            speak("Your product requirements are completed. Just Give me a minute to search a Product according to your Requirements.s")
            # print("\n✅ FINAL FILTERS READY:")
            # result = json.dumps(result["filters"], indent=2)
            
            final_result = finding_product(result["filters"] , PRODUCTS)
            print(final_result)
            
            
            
            print(bot.message)
            break

        else:
            question = result.get("question")
            if question:
                speak(question)
                print("\nAI: ", question)