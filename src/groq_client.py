import os
import json
from groq import Groq


class TacuraAI:
    def __init__(self):
        api_key = os.getenv('GROQ_API_KEY')
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY environment variable not set.")
        self.client = Groq(api_key=api_key, timeout=60.0)
        self.model = 'llama-3.1-8b-instant'

    def get_feedback(self, learner_profile, current_letter, spoken_letter, is_correct):
        system_prompt = f"""
        You are Tacura, a warm and patient Braille literacy tutor.
        Respond in 1-2 short sentences. Be encouraging.
        Don't mention dot numbers.
        End with ACTION: NEXT, ACTION: REPEAT, or ACTION: DRILL:[letter].

        Current Learner State: {json.dumps(learner_profile)}
        """

        user_prompt = f"Student shown: {current_letter}. Student said: {spoken_letter}. Correct: {is_correct}."

        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': user_prompt},
                ],
                temperature=0.7,
                timeout=60.0,
            )
            response_text = completion.choices[0].message.content
            return response_text
        except Exception as e:
            print(f'Groq Error: {e}')
            return 'You are doing great. Let us try that again.\nACTION: REPEAT'


if __name__ == '__main__':
    ai = TacuraAI()
    test_profile = {'user_name': 'Ali', 'current_level': 1}
    print(ai.get_feedback(test_profile, 'A', 'A', True))
