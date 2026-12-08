"""Reviewed basketball foul and violation corpus used by retrieval and explanations."""

FOUL_URL = 'https://official.nba.com/rule-no-12-fouls-and-penalties/'
VIOLATION_URL = 'https://official.nba.com/rule-no-10-violations-and-penalties/'
FIBA_URL = 'https://www.fiba.basketball/en/landing/official-basketball-rules'


def rule(id, title, animation, keywords, summary, detail, penalty, steps, url=FIBA_URL):
    return {'id': id, 'title': title, 'icon': 'flag', 'animation': animation, 'keywords': keywords,
            'summary': summary, 'detail': detail, 'penalty': penalty,
            'steps': [{'title': title_, 'text': text} for title_, text in steps], 'url': url}


RULES = {
    'stoppage': rule('stoppage', 'Official signal and stopped play', 'stoppage', ['stop clock', 'stoppage', 'official signal', 'raised arm'],
        'An official signal can stop play without establishing the exact violation or penalty.',
        'An open raised palm is a stop-clock signal; a raised clenched fist is a foul stop-clock signal. The subsequent report and play context identify the specific call. A raised arm with unresolved fingers cannot establish the foul type.',
        'The restart depends on the identified call. Do not infer possession or free throws from a raised arm alone.',
        [('Live play', 'Follow the current play.'), ('Official signal', 'The official signals and play stops.'), ('Check restart', 'Look for the specific report and the restart location before inferring the penalty.')]),
    'contact': rule('contact', 'Personal foul', 'contact', ['personal', 'contact', 'foul', 'push', 'hold'],
        'Illegal physical contact that gives one player an unfair advantage.',
        'A personal foul is determined from contact, position and play context. The record may not describe the exact contact point or intention; do not infer those details.',
        'Usually possession for the opponent; free throws depend on shooting status and team-foul penalties.',
        [('Observe play', 'Players establish legal positions.'), ('Identify contact', 'A push, hold or illegal screen affects an opponent.'), ('Resume play', 'Apply the applicable foul penalty.')]),
    'shooting': rule('shooting', 'Shooting foul', 'shooting', ['shooting', 'free throw', 'shot', 'two shots', 'three shots'],
        'Illegal contact against a player during a continuous shooting motion.',
        'Two shots are usual for a missed two-point attempt, three for a missed three-point attempt, and one bonus shot after a made basket. Specific game and league rules govern exceptions.',
        'Award the number of free throws in the match record.',
        [('Shooting motion', 'The shooter starts a continuous shot.'), ('Illegal contact', 'The defender contacts arm or body during it.'), ('Award shots', 'Use shot position and result in the record.')]),
    'blocking': rule('blocking', 'Blocking foul', 'blocking', ['blocking', 'block', 'defense', 'path'],
        'A defender impedes an opponent with illegal position or movement.',
        'Defenders may move laterally or backward legally. Movement alone does not prove blocking; timing and contact location matter.',
        'Possession for the opponent unless shooting status or team-foul rules add free throws.',
        [('Check path', 'Review the offensive player’s path.'), ('Check timing', 'Determine whether the defender legally established position.'), ('Apply outcome', 'Award possession or applicable free throws.')]),
    'charge': rule('charge', 'Player-control charge', 'charge', ['charge', 'offensive foul', 'control foul', 'collision'],
        'An offensive player with the ball initiates illegal contact against a legal defender.',
        'Focus on when the defender established position and where contact occurred. Simplifying this call to “who moved first” is incorrect.',
        'Opponent inbound; team-control fouls do not automatically produce bonus free throws.',
        [('Legal defender', 'A defender reaches a legal position.'), ('Initiating contact', 'The ball handler pushes into that defender.'), ('Change possession', 'Award the ball to the opponent.')]),
    'offensive': rule('offensive', 'Offensive foul', 'offensive', ['offensive foul', 'push off', 'illegal screen'],
        'Offensive illegal contact, including push-offs and illegal screens, is not always a charge.',
        'The play record may only say offensive foul. Review whether the action was a push-off, illegal screen or player-control contact.',
        'Opponent inbound; ordinary team-control fouls do not automatically trigger bonus shots.',
        [('Offensive action', 'The offense creates illegal space or contact.'), ('Advantage', 'The action puts the defense at an unfair disadvantage.'), ('Resume', 'Award possession to the opponent.')]),
    'loose_ball': rule('loose_ball', 'Loose-ball foul', 'loose_ball', ['loose ball', 'rebound', 'grab', 'no control'],
        'A foul while neither team controls the ball, often during a rebound.',
        'Legal positioning remains required when the ball is loose. Pulling, pushing or impeding an opponent remains illegal.',
        'Use the match record: possession, bonus free throws or a separate technical call may apply.',
        [('Loose ball', 'Neither team has player control.'), ('Illegal contact', 'A player grabs or pushes an opponent.'), ('Apply record', 'Execute every call in the stoppage separately.')]),
    'technical': rule('technical', 'Technical foul', 'technical', ['technical', 'T', 'behavior', 'unsportsmanlike'],
        'A non-contact penalty for conduct, procedure or unsportsmanlike behavior.',
        'One-player and double technical fouls have different consequences. A technical foul does not automatically change existing possession.',
        'Follow the record; ordinary unsportsmanlike technical fouls often carry one free throw.',
        [('Identify behavior', 'Behavior or procedure requires a penalty.'), ('Report call', 'The official signals and records it.'), ('Resume correctly', 'Distinguish single and double technicals.')]),
    'double_technical': rule('double_technical', 'Double technical foul', 'technical', ['double technical', 'both technical', 'double T'],
        'Technical fouls are charged to players from both teams in the same stoppage.',
        'A double technical generally does not create a single-player technical free throw by itself. Other calls in the same stoppage are executed separately.',
        'Resume according to the remaining calls and original possession.',
        [('Both involved', 'Players from both teams are charged.'), ('No one-player T by itself', 'Do not invent an individual technical free throw.'), ('Resume', 'Apply the original or remaining possession.')]),
    'flagrant': rule('flagrant', 'Flagrant foul', 'contact', ['flagrant', 'excessive', 'dangerous'],
        'Contact that is excessive or creates a safety risk is penalized more severely.',
        'Severity, intent shown by action and whether a windup or follow-through occurs affect classification. Do not infer intent from one frame.',
        'Free throws and possible disqualification follow the applicable game record and rules.',
        [('Assess severity', 'Review contact force and safety.'), ('Classify', 'Apply the flagrant category, if supported.'), ('Apply penalty', 'Use the record for shots and status.')], FOUL_URL),
    'unsportsmanlike': rule('unsportsmanlike', 'Unsportsmanlike foul (FIBA)', 'unsportsmanlike', ['unsportsmanlike', 'transition', 'legitimate play'],
        'A FIBA contact foul meeting an unsportsmanlike criterion, such as no legitimate attempt to play the ball within the spirit of the rules.',
        'Criteria include no legitimate attempt on the ball, excessive hard contact and certain unnecessary transition or fast-break contacts. This is distinct from a non-contact technical foul. The scene shows one example; it does not cover all criteria.',
        'Free throws and the applicable frontcourt throw-in follow FIBA rules and the recorded play; made-shot and other cases must be treated separately.',
        [('Transition', 'An opponent starts a fast break.'), ('Illegal grab', 'The defender makes no legitimate play on the ball.'), ('Stronger penalty', 'Apply the unsportsmanlike-foul penalty.')]),
    'travel': rule('travel', 'Traveling', 'travel', ['travel', 'steps', 'pivot'], 'A player holding the ball moves feet illegally before a legal dribble, pass or shot.',
        'Identify when player control begins and which foot is the pivot. Steps alone do not prove a violation if ball release timing supports the play.',
        'Opponent inbound at the nearest spot.', [('Control', 'Establish possession and pivot foot.'), ('Check movement', 'Compare foot movement with ball release.'), ('Violation', 'Award the ball to the opponent.')], VIOLATION_URL),
    'double_dribble': rule('double_dribble', 'Double dribble', 'double_dribble', ['double dribble', 'second dribble'], 'A player starts a new dribble after ending the previous dribble without a legal exception.',
        'Both hands touching the ball or allowing it to rest can end a dribble. A shot, an opponent’s touch or other rule-defined loss of control can allow a new dribble; the example assumes none of these exceptions.',
        'Opponent inbound.', [('First dribble', 'The player legally dribbles.'), ('Dribble ends', 'The ball comes to rest or both hands touch it.'), ('New dribble', 'No exception applies; violation.')], VIOLATION_URL),
    'carrying': rule('carrying', 'Carrying / palming', 'carrying', ['carry', 'palm', 'turn over'], 'The ball comes to rest in one hand while the player turns it downward during a dribble.',
        'Review hand position and ball orientation. Ordinary brief contact with the hand can be legal; the violation occurs when the ball rests or is turned over.',
        'Opponent inbound.', [('Dribble', 'The player drives with one hand.'), ('Ball rests', 'The hand moves under the ball.'), ('Violation', 'Award the ball to the opponent.')], VIOLATION_URL),
    'out_of_bounds': rule('out_of_bounds', 'Out of bounds', 'out_of_bounds', ['out of bounds', 'boundary', 'last touch'], 'The ball or player touches outside the boundary, and possession follows the last legal touch.',
        'The ball rolling toward a side does not determine possession. Identify the last player to touch it before crossing the boundary.',
        'Opponent of the last touching team inbounds.', [('Last touch', 'Identify who touched last.'), ('Boundary', 'The ball crosses or touches outside.'), ('Inbound', 'Award the opponent the throw-in.')], VIOLATION_URL),
    'backcourt': rule('backcourt', 'Backcourt violation', 'backcourt', ['backcourt', 'frontcourt', 'return'], 'Team control cannot return the ball to the backcourt after it establishes frontcourt position.',
        'Last touch, team control and frontcourt status must all be established. A deflection by the defense can remove the violation.',
        'Opponent inbound in the frontcourt.', [('Frontcourt', 'Team control establishes frontcourt.'), ('Return', 'Ball returns to backcourt with team control.'), ('Violation', 'Opponent receives the ball.')], VIOLATION_URL),
    'kick_ball': rule('kick_ball', 'Kick ball', 'kick_ball', ['kick', 'foot', 'leg'], 'Deliberately kicking or striking the ball with any part of the leg is a violation.',
        'Incidental contact with the foot or leg is not automatically a kick-ball violation.',
        'Opponent inbound.', [('Contact', 'Ball contacts a lower limb.'), ('Intent', 'Determine whether action was deliberate.'), ('Resume', 'Opponent inbounds if deliberate.')], VIOLATION_URL),
    'goaltending': rule('goaltending', 'Goaltending', 'goaltending', ['goaltending', 'shot on way down'], 'Touching a shot while it is completely above ring level and descending toward the basket, or after a qualifying backboard contact, can be goaltending.',
        'Trajectory, ring height and the shot’s chance of entering the basket matter. This scene shows defensive goaltending on a two-point attempt, not an automatic foul or free-throw award.',
        'Award the applicable shot value for defensive goaltending; offensive and free-throw cases have separate outcomes.', [('Shot path', 'The shot descends above ring level.'), ('Illegal touch', 'The defender touches the descending shot.'), ('Award points', 'Award the two-point basket in this example.')], FIBA_URL),
    'basket_interference': rule('basket_interference', 'Basket interference', 'basket_interference', ['interference', 'basket', 'rim'], 'Touching the ball while it is on the ring, or other rule-defined interference with the basket, can be a violation.',
        'Player, ball and basket position matter. Do not reduce this call to “touching the rim” without checking whether that contact is illegal.',
        'Award the appropriate basket or possession according to the rule.', [('Shot near basket', 'The ball is in the protected area.'), ('Illegal contact', 'A player touches ball, rim or net illegally.'), ('Outcome', 'Apply score or possession.')], VIOLATION_URL),
    'three_seconds': rule('three_seconds', 'Three-second violation', 'three_seconds', ['three seconds', 'lane', 'key'], 'An offensive player may not remain continuously in the lane for more than three seconds while team control exists.',
        'Continuous presence, team control and losing position near the lane line affect the count.',
        'Opponent inbound.', [('Lane presence', 'Offense occupies the lane.'), ('Count', 'Presence continues beyond three seconds.'), ('Violation', 'Opponent receives the ball.')], VIOLATION_URL),
    'eight_seconds': rule('eight_seconds', 'Eight-second violation', 'eight_seconds', ['eight seconds', 'advance', 'backcourt'], 'The offensive team must advance the ball to the frontcourt within eight seconds.',
        'Team control, deflections, timeouts and stoppages affect how the count resumes.',
        'Opponent inbound.', [('Team control', 'Backcourt control starts the count.'), ('Advance', 'Ball does not reach frontcourt in time.'), ('Violation', 'Opponent receives the ball.')], VIOLATION_URL),
    'shot_clock': rule('shot_clock', 'Shot-clock violation', 'shot_clock', ['shot clock', '24 seconds', '14 seconds'], 'The ball must leave the shooter’s hand before the shot-clock signal, then enter the basket or touch the ring for a valid attempt.',
        'Ring contact may occur after the shot-clock signal if the ball was released in time. A shot-clock violation is not determined simply by whether ring contact happened before zero. Possession and reset situations follow their applicable rules.',
        'Opponent inbound.', [('Control', 'The applicable shot clock is running.'), ('No timely release', 'The signal sounds with the ball still held.'), ('Violation', 'Opponent receives the ball.')], FIBA_URL),
    'five_seconds': rule('five_seconds', 'Five-second inbound violation', 'five_seconds', ['five seconds', 'inbound', 'throw in'], 'The inbounder must release the ball within five seconds after the throw-in begins.',
        'This is distinct from a closely-guarded dribbler rule. Check which five-second provision the competition applies.',
        'Opponent receives the inbound pass.', [('Throw-in begins', 'The inbounder is ready and the clock starts.'), ('Release', 'Ball is not released in five seconds.'), ('Violation', 'Opponent inbounds.')], VIOLATION_URL),
    'bonus': rule('bonus', 'Team-foul penalty', 'bonus', ['bonus', 'team fouls', 'fifth foul', 'penalty'], 'After a team reaches the applicable foul count, qualifying non-shooting defensive fouls may result in free throws.',
        'Do not say every foul after bonus receives shots. Shooting fouls, team-control fouls and technical fouls follow their own rules.',
        'Free throws only for qualifying fouls under the active rule system.', [('Team count', 'Count qualifying team fouls.'), ('Bonus status', 'Apply the applicable period rule.'), ('Current call', 'Determine whether this foul qualifies.')]),
}


def retrieve(question, rule_id=None):
    text = question.lower()
    scores = []
    for key, item in RULES.items():
        score = sum(2 for term in item['keywords'] if term.lower() in text) + (2 if key == rule_id else 0)
        scores.append((score, key))
    selected = [RULES[key] for score, key in sorted(scores, reverse=True)[:3] if score > 0]
    return selected or [RULES.get(rule_id, RULES['shooting'])]
