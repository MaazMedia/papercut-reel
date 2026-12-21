CTA = ("SEND THIS", "TO A FRIEND", "send")
BEATS = [
    (0.00, 0.50, "split", "s_warp", "STOP ASKING THIS"),
    (0.50, 2.85, "split", "s_nobubble", 'STOP ASKING "ARE YOU INTERESTED?"'),
    (2.85, 6.15, "split", "+", "IT PUTS THEM ON THE SPOT"),
    (6.15, 9.15, "full", "s_network", "ASK WHO WOULD BENEFIT"),
    (9.15, 11.35, "full", "s_yes", "WAY EASIER TO SAY YES"),
    (11.35, 13.55, "full", "s_call", 'HALF THE TIME: "ACTUALLY... ME"'),
    (13.55, 16.25, "full", "s_list", "A 10/10 SALES CALL QUESTION"),
    (16.25, 18.75, "full", "s_money", "FOR HIGH-BUDGET CLIENTS"),
    (18.75, DUR, "speaker", None, None),
]
