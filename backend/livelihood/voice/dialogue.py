"""Conversation state machine for household livelihood mapping (English and Hindi prompts).

Rules: ask for consent first; never fill a slot that was not said; re-ask at most twice, then record
"not provided"; read back a summary and save ONLY after the person confirms.
"""
import uuid

from ..config import ACTIVITIES
from . import nlu

HI_ACT = {"crop_farming": "खेती", "agri_labour": "खेत मजदूरी", "dairy": "डेयरी / दूध", "small_livestock": "बकरी / मुर्गी पालन",
          "fishing": "मछली पालन", "forest_produce": "वनोपज", "construction_labour": "निर्माण मजदूरी",
          "nonfarm_casual": "अन्य दिहाड़ी", "public_works": "मनरेगा", "petty_trade": "छोटी दुकान / व्यापार",
          "handicraft": "हस्तशिल्प", "tailoring": "सिलाई", "transport": "गाड़ी चलाना", "repair_services": "मरम्मत का काम",
          "salaried": "नियमित नौकरी"}
EDU_LABEL = {"en": {"none": "no schooling", "primary": "primary", "middle": "middle (class 8)", "secondary": "class 10",
                    "higher_secondary": "class 12", "graduate": "graduate"},
             "hi": {"none": "स्कूल नहीं गए", "primary": "प्राथमिक", "middle": "आठवीं", "secondary": "दसवीं",
                    "higher_secondary": "बारहवीं", "graduate": "स्नातक"}}

P = {
    "consent": {"en": "Namaste. I will ask a few questions about how your household earns a living, to suggest suitable skill training. Your answers are saved only if you agree at the end. Shall we start?",
                "hi": "नमस्ते। मैं आपके परिवार की आजीविका के बारे में कुछ सवाल पूछूँगा, ताकि सही कौशल प्रशिक्षण सुझा सकूँ। आपके उत्तर तभी सहेजे जाएंगे जब आप अंत में सहमति देंगे। क्या हम शुरू करें?"},
    "no_consent": {"en": "No problem. Nothing has been saved. Thank you.", "hi": "कोई बात नहीं। कुछ भी सहेजा नहीं गया। धन्यवाद।"},
    "activities": {"en": "What work does your household do to earn money? Please tell me all of them, for example farming, farm labour, cows or goats, construction, a shop, tailoring.",
                   "hi": "आपका परिवार कमाई के लिए कौन-कौन से काम करता है? सभी काम बताइए, जैसे खेती, खेत मजदूरी, गाय या बकरी, निर्माण मजदूरी, दुकान, सिलाई।"},
    "activities_retry": {"en": "Sorry, I did not catch any work activity. Could you say it again, in simple words?",
                         "hi": "माफ़ कीजिए, मैं कोई काम नहीं समझ पाया। कृपया आसान शब्दों में फिर से बताइए।"},
    "more": {"en": "I heard: {acts}. Is there any other work, like MGNREGA, livestock, labour in another place, or a small business? Say no if that is all.",
             "hi": "मैंने सुना: {acts}। क्या कोई और काम भी है, जैसे मनरेगा, पशुपालन, बाहर मजदूरी, या छोटा व्यापार? अगर बस इतना ही है तो 'नहीं' कहिए।"},
    "primary": {"en": "Which of these brings the most income: {acts}?", "hi": "इनमें से सबसे ज़्यादा कमाई किस काम से होती है: {acts}?"},
    "months": {"en": "About how many months in a year does the household do {act}?",
               "hi": "साल में लगभग कितने महीने परिवार {act} का काम करता है?"},
    "migration": {"en": "Does anyone in the household go to another place for work for part of the year?",
                  "hi": "क्या परिवार में कोई साल के कुछ समय काम के लिए बाहर जाता है?"},
    "education": {"en": "What is the highest class that anyone in the household has passed?",
                  "hi": "परिवार में किसी ने सबसे ज़्यादा कौन सी कक्षा पास की है?"},
    "skill": {"en": "Does anyone have a skill such as tailoring, driving, masonry, weaving or repair work? Say no if not.",
              "hi": "क्या किसी के पास कोई हुनर है, जैसे सिलाई, ड्राइविंग, राजमिस्त्री, बुनाई या मरम्मत? न हो तो 'नहीं' कहिए।"},
    "training": {"en": "Has anyone in the household received any skill training before?",
                 "hi": "क्या परिवार में किसी ने पहले कोई कौशल प्रशिक्षण लिया है?"},
    "confirm": {"en": "Here is what I understood. {summary} Is this correct? Say yes to save, or no to start again.",
                "hi": "मैंने यह समझा: {summary} क्या यह सही है? सहेजने के लिए 'हाँ' कहिए, या फिर से शुरू करने के लिए 'नहीं'।"},
    "saved": {"en": "Thank you. The information is saved. Your household's livelihood group and suggested training are shown on the screen.",
              "hi": "धन्यवाद। जानकारी सहेज ली गई है। आपके परिवार का आजीविका समूह और सुझाए गए प्रशिक्षण स्क्रीन पर दिख रहे हैं।"},
    "yn_retry": {"en": "Please answer yes or no.", "hi": "कृपया हाँ या नहीं में उत्तर दीजिए।"},
    "skip": {"en": "Okay, I will leave that as not provided.", "hi": "ठीक है, इसे 'नहीं बताया' मान लेता हूँ।"},
}


def act_names(acts, lang):
    return ", ".join(HI_ACT[a] if lang == "hi" else ACTIVITIES[a]["short"].lower() for a in acts)


class Session:
    def __init__(self, lang="en"):
        self.id = uuid.uuid4().hex
        self.lang = lang if lang in ("en", "hi") else "en"
        self.state = "consent"
        self.slots = {"activities": [], "evidence": {}, "primary_occupation": None, "months": {},
                      "seasonal_migration": None, "highest_education_in_household": None,
                      "existing_vocational_skill": None, "received_vocational_training": None}
        self.retries = 0
        self.months_queue = []
        self.done = False
        self.confirmed = False
        self.transcript = []

    def say(self, key, **kw):
        return P[key][self.lang].format(**kw)

    def start(self):
        return self._reply(self.say("consent"))

    def _reply(self, text):
        self.transcript.append({"role": "assistant", "text": text})
        return {"session_id": self.id, "state": self.state, "prompt": text, "slots": self.slots,
                "done": self.done, "confirmed": self.confirmed, "language": self.lang}

    def _retry(self, key, next_state, on_skip=None):
        self.retries += 1
        if self.retries > 2:
            self.retries = 0
            if on_skip:
                on_skip()
            self.state = next_state
            return self.say("skip") + " " + self._prompt_for(next_state)
        return self.say(key)

    def _prompt_for(self, state):
        if state == "primary":
            return self.say("primary", acts=act_names(self.slots["activities"], self.lang))
        if state == "months":
            return self.say("months", act=act_names([self.months_queue[0]], self.lang))
        return self.say(state)

    def _after_activities(self):
        acts = self.slots["activities"]
        if len(acts) > 1:
            self.state = "primary"
        else:
            self.slots["primary_occupation"] = acts[0]
            self._start_months()
        return self._prompt_for(self.state)

    def _start_months(self):
        self.months_queue = list(self.slots["activities"])[:5]
        self.state = "months" if self.months_queue else "migration"

    def summary(self):
        s, L = self.slots, self.lang
        if L == "hi":
            parts = [f"काम: {act_names(s['activities'], L)}।"]
            if s["primary_occupation"]:
                parts.append(f"मुख्य कमाई: {act_names([s['primary_occupation']], L)}।")
            if s["months"]:
                parts.append("महीने: " + ", ".join(f"{HI_ACT[a]} {m}" for a, m in s["months"].items()) + "।")
            if s["seasonal_migration"] is not None:
                parts.append("बाहर काम पर जाना: " + ("हाँ" if s["seasonal_migration"] else "नहीं") + "।")
            if s["highest_education_in_household"]:
                parts.append(f"सबसे ज़्यादा पढ़ाई: {EDU_LABEL['hi'][s['highest_education_in_household']]}।")
        else:
            parts = [f"Work: {act_names(s['activities'], L)}."]
            if s["primary_occupation"]:
                parts.append(f"Main income: {act_names([s['primary_occupation']], L)}.")
            if s["months"]:
                parts.append("Months per year: " + ", ".join(f"{ACTIVITIES[a]['short'].lower()} {m}" for a, m in s["months"].items()) + ".")
            if s["seasonal_migration"] is not None:
                parts.append("Seasonal migration: " + ("yes" if s["seasonal_migration"] else "no") + ".")
            if s["highest_education_in_household"]:
                parts.append(f"Highest education: {EDU_LABEL['en'][s['highest_education_in_household']]}.")
        return " ".join(parts)

    def turn(self, text):
        self.transcript.append({"role": "user", "text": text})
        st = self.state
        if st == "consent":
            yn = nlu.yes_no(text)
            if yn is None:
                return self._reply(self.say("yn_retry"))
            if not yn:
                self.state, self.done = "end", True
                return self._reply(self.say("no_consent"))
            self.state = "activities"
            return self._reply(self.say("activities"))
        if st in ("activities", "more"):
            acts, ev = nlu.extract_activities(text)
            if st == "more" and nlu.yes_no(text) is False and not acts:
                self.retries = 0
                return self._reply(self._after_activities())
            if not acts:
                if st == "more":
                    return self._reply(self.say("yn_retry"))
                return self._reply(self._retry("activities_retry", "activities"))
            for a in acts:
                if a not in self.slots["activities"]:
                    self.slots["activities"].append(a)
                    self.slots["evidence"][a] = ev[a]
            self.retries = 0
            self.state = "more"
            return self._reply(self.say("more", acts=act_names(self.slots["activities"], self.lang)))
        if st == "primary":
            acts, _ = nlu.extract_activities(text)
            pick = [a for a in acts if a in self.slots["activities"]]
            if len(pick) == 1:
                self.slots["primary_occupation"] = pick[0]
                self.retries = 0
                self._start_months()
                return self._reply(self._prompt_for(self.state))
            self.retries += 1
            if self.retries <= 2:
                return self._reply(self._prompt_for("primary"))
            self.retries = 0
            self._start_months()
            return self._reply(self.say("skip") + " " + self._prompt_for(self.state))
        if st == "months":
            a = self.months_queue[0]
            n = nlu.extract_number(text, 1, 12)
            if n is None and self.retries < 2:
                self.retries += 1
                return self._reply(self._prompt_for("months"))
            if n is not None:
                self.slots["months"][a] = n
            self.retries = 0
            self.months_queue.pop(0)
            self.state = "months" if self.months_queue else "migration"
            return self._reply(self._prompt_for(self.state))
        if st in ("migration", "training"):
            yn = nlu.yes_no(text)
            slot = "seasonal_migration" if st == "migration" else "received_vocational_training"
            nxt = "education" if st == "migration" else "confirm"
            if yn is None and self.retries < 2:
                self.retries += 1
                return self._reply(self.say("yn_retry"))
            self.slots[slot] = yn
            self.retries = 0
            self.state = nxt
            if nxt == "confirm":
                return self._reply(self.say("confirm", summary=self.summary()))
            return self._reply(self._prompt_for(nxt))
        if st == "education":
            lvl, _ = nlu.extract_education(text)
            if lvl is None and self.retries < 2:
                self.retries += 1
                return self._reply(self._prompt_for("education"))
            self.slots["highest_education_in_household"] = lvl
            self.retries = 0
            self.state = "skill"
            return self._reply(self._prompt_for("skill"))
        if st == "skill":
            skills = nlu.extract_skill(text)
            self.slots["existing_vocational_skill"] = skills[0] if skills else ("none" if nlu.yes_no(text) is False else None)
            self.state = "training"
            return self._reply(self._prompt_for("training"))
        if st == "confirm":
            yn = nlu.yes_no(text)
            if yn is None:
                return self._reply(self.say("yn_retry"))
            if yn:
                self.confirmed, self.done, self.state = True, True, "saved"
                return self._reply(self.say("saved"))
            lang = self.lang
            self.__init__(lang)
            self.state = "activities"
            return self._reply(self.say("activities"))
        return self._reply("")
