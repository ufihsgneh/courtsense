from .knowledge import RULES
from .schemas import Event, Explanation


MAPPING = {
    'blocking': 'blocking',
    'player_control_foul': 'charge',
    'offensive_foul': 'offensive',
    'shooting_foul': 'shooting',
    'loose_ball_foul': 'loose_ball',
    'personal_foul': 'contact',
    'technical_foul': 'technical',
    'double_technical': 'double_technical',
    'travel': 'travel',
    'double_dribble': 'double_dribble',
    'out_of_bounds': 'out_of_bounds',
    'carrying': 'carrying',
    'backcourt': 'backcourt',
    'kick_ball': 'kick_ball',
    'goaltending': 'goaltending',
    'basket_interference': 'basket_interference',
    'three_seconds': 'three_seconds',
    'eight_seconds': 'eight_seconds',
    'shot_clock': 'shot_clock',
    'five_seconds': 'five_seconds',
    'flagrant': 'flagrant',
}


def explain_event(event: Event) -> Explanation:
    key = event.rule_id if event.rule_id in RULES else ('stoppage' if event.gesture_type=='foul_signal' else MAPPING.get(event.gesture_type,'contact'))
    rule = RULES.get(key, RULES['contact'])
    facts = event.facts
    if facts:
        steps = [
            {'title': 'What happened', 'text': event.description or event.title or rule['summary']},
            {'title': 'Applicable rule', 'text': 'The official report alone does not identify a specific foul type.' if event.gesture_type=='foul_signal' else rule['summary']},
            {'title': 'Game impact', 'text': facts.get('penalty') or rule['penalty']},
        ]
        return Explanation(
            event_id=event.event_id,
            headline=event.title or rule['title'],
            general_rule=('The observed signal does not by itself establish a specific foul type. Select a rule example to compare.' if event.gesture_type=='foul_signal' else rule['summary']),
            consequence=facts.get('penalty'),
            evidence=event.evidence,
            steps=steps,
            rule_id=rule['id'],
            rule_title=rule['title'],
            animation=rule['animation'],
            source_label='Match record' if event.record_url else 'Broadcast commentary' if event.source=='broadcast_commentary' else 'Clip observation',
        )
    limitations = list(event.missing_information)
    if not event.fouling_team:
        limitations.append('The responsible team is not confirmed by an independent record.')
    if key in {'contact','blocking','shooting','loose_ball'}:
        limitations.append('The clip context does not establish the exact free-throw award or restart.')
    consequence = rule['penalty'] if event.status == 'confirmed' and key not in {'contact','blocking','shooting','loose_ball'} else None
    prefix = 'Possible ' if event.status == 'provisional' else ''
    return Explanation(
        event_id=event.event_id,
        headline=prefix + rule['title'],
        general_rule=rule['summary'],
        consequence=consequence,
        limitations=limitations,
        evidence=event.evidence,
        steps=rule['steps'],
        rule_id=rule['id'],
        rule_title=rule['title'],
        animation=rule['animation'],
        source_label='Visual observation',
    )
