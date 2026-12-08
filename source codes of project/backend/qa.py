"""Fixed-question answers grounded in event facts and retrieved rules."""
import json
import os
import urllib.request

from .knowledge import RULES, retrieve

MODEL_URL = os.environ.get('MODEL_URL', 'http://127.0.0.1:8011')


def intent(text: str) -> str:
    value = text.lower()
    if any(term in value for term in ['free throw', '罚球', '为什么罚']):
        return 'free_throws'
    if any(term in value for term in ['possession', 'whose ball', '谁的球', '球权']):
        return 'possession'
    if any(term in value for term in ['signal', 'gesture', '手势', '信号']):
        return 'signal'
    if any(term in value for term in ['simple', 'simpler', 'simply', '简单', '没听懂']):
        return 'simple'
    if any(term in value for term in ['rule', '规则']):
        return 'rule'
    return 'why_foul'


def event_answer(event, question, at, siblings=None) -> str:
    kind = intent(question)
    facts = event.facts
    rule = RULES.get(event.rule_id, RULES['contact'])
    clock = f'Period {event.period}, {event.game_clock}: ' if event.period and event.game_clock else ''
    resume = facts.get('resume_time')
    complete = resume is None or at >= float(resume)

    if kind == 'possession':
        if facts.get('next_possession') and complete:
            return f'{clock}{facts["next_possession"]} regain possession. {facts.get("possession_reason", "")}'.strip()
        if facts.get('free_throws') and not complete:
            return f'{clock}The shot is still being processed. The record awards {facts["free_throws"]} free throw(s); final possession depends on the last result and rebound.'
        return f'{clock}The available record does not confirm the next possession. Check the restart sequence.'
    if kind == 'free_throws':
        separate=[e for e in (siblings or []) if e.gesture_type=='technical_foul' and e.facts.get('free_throws')]
        if event.gesture_type=='loose_ball_foul' and facts.get('free_throws')==0 and separate:
            technical=separate[0]
            return f'{clock}The loose-ball foul itself has no ordinary free throws recorded. The separate technical foul awards {technical.facts["free_throws"]} free throw(s). These are different calls.'
        if event.gesture_type == 'double_technical':
            return f'{clock}This is a double technical foul. It does not create a one-player technical free throw by itself; separate calls decide the restart.'
        if facts.get('free_throws') is None:
            if event.gesture_type=='foul_signal':
                return f'{clock}The official report does not establish the free-throw award. The saved signal frame can help you inspect the action, but it cannot confirm a number.'
            return f'{clock}The available clip does not establish the free-throw award. A raised arm or a player close-up cannot determine the number. {rule["summary"]}'
        if facts.get('free_throws'):
            reason = 'shooting-foul contact during a continuous shot' if 'shooting' in event.gesture_type else 'the call recorded for this play'
            return f'{clock}{facts.get("shooter") or "The shooting player"} is awarded {facts["free_throws"]} free throw(s). The penalty comes from {reason}, not from every foul after a team-foul threshold.'
        return f'{clock}No free throws are recorded for this call. The recorded impact is {facts.get("penalty", rule["penalty"])}.'
    if kind == 'signal':
        label=facts.get('signal_label')
        return f'{clock}'+(f'The observed action is {label.lower()}. ' if label else '')+'Use the outlined arm and the saved signal frame to inspect the action. A general raised arm does not identify the exact foul or the awarded penalty.'
    if kind == 'simple':
        if event.gesture_type=='foul_signal':
            return f'{clock}The official is reporting a decision. The exact call and penalty are not established. Inspect the saved signal frame, or compare a general rule example.'
        player = facts.get('player') or event.title or rule['title']
        return f'{clock}In short: {player}. {rule["summary"]} Impact: {facts.get("penalty", rule["penalty"])}'
    if kind == 'rule':
        if event.gesture_type=='foul_signal':
            return 'The signal in this clip does not establish an exact foul type. You can compare it with a rule example, but the example is not a reconstruction of this call.'
        return f'{clock}{rule["title"]}: {rule["detail"]}'
    if event.gesture_type=='foul_signal':
        return f'{clock}{event.description or "An official signal is visible."} The exact contact, responsible player and penalty are not established by this signal alone.'
    attribution=' '.join(str(facts[k]) for k in ['team','player'] if facts.get(k))
    context=(attribution+' · ') if attribution else ''
    origin='The match record reports' if event.record_url else 'The broadcast commentary refers to'
    return f'{clock}{origin} {context}{rule["title"].lower()}. {rule["summary"]} {facts.get("penalty", "The exact penalty is not established in the clip.")}'


def answer_open(question, event, at, conversation):
    from .runtime import lightweight
    if lightweight():
        from .answer_bank import precomputed_answer
        return precomputed_answer(question,event,at)
    kind = intent(question)
    if event and event.facts and kind != 'rule':
        return event_answer(event, question, at), 'event_rules'
    selected = retrieve(question, event.rule_id if event else None)
    facts = dict(event.facts) if event else {}
    if event and event.facts.get('resume_time') and at < float(event.facts['resume_time']):
        for field in ['free_throw_results', 'next_possession', 'last_free_throw_made']:
            facts.pop(field, None)
    payload = {
        'question': question,
        'related_event': {'title': event.title, 'period': event.period, 'clock': event.game_clock, 'facts': facts} if event else None,
        'rules': [{key: rule[key] for key in ['id', 'title', 'summary', 'detail', 'penalty']} for rule in selected],
        'recent_conversation': conversation[-6:],
    }
    system = ('Answer in clear English. Use only supplied facts as this-play facts and supplied rules as rule sources. '
              'Do not invent contact points, spoken words, motives, scores or future outcomes. If a specific detail is missing, say which one is missing and give the useful general rule. '
              'Use 2-4 sentences, without mentioning that you are an AI or showing reasoning.')
    try:
        request = urllib.request.Request(MODEL_URL + '/generate', data=json.dumps({
            'system': system, 'prompt': json.dumps(payload, ensure_ascii=False), 'max_tokens': 300,
        }).encode(), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=45) as response:
            body = json.load(response)['text'].strip()
        if not body:
            raise ValueError('empty generation')
        return body, 'Qwen3-VL-8B/local'
    except Exception:
        rule = selected[0]
        return f'{rule["summary"]} {rule["detail"]} General impact: {rule["penalty"]}', 'rule_library'
