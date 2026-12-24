"""Per-step teaching detail for the Unit 4 January 2026 typing lesson.

Every step gets a specific reason (shown in "Why this step?"), two progressive
hints (shown in Help -> Give me a hint) and a concrete check sentence, instead
of repeating one generic explanation for a whole activity.
"""
from __future__ import annotations

from typing import Any

U4_TYPING_EXTRAS: dict[str, dict[str, Any]] = {
    # ------------------------------------------------------------------ flowchart
    "u4-flow-01": {
        "why": "Every flowchart begins with one START oval so the reader knows where execution starts. Without it the chart has no entry point.",
        "hints": [
            "Choose Start from the palette (or the Add START shape button) to place a START oval.",
            "Only one START is needed. You can drag it later if the chart gets crowded.",
        ],
        "check": "There is exactly one START oval at the top of your chart.",
    },
    "u4-flow-02": {
        "why": "firstName is the first of the three inputs the brief lists. INPUT shapes are parallelograms, and arrows show the order of execution.",
        "hints": [
            "Add an Input shape and label it 'INPUT firstName'.",
            "Drag from the bottom dot of START to the new shape to connect them.",
        ],
        "check": "START points down to an INPUT parallelogram labelled firstName.",
    },
    "u4-flow-03": {
        "why": "The brief asks for the user's full name, so the surname is collected separately before the count is chosen.",
        "hints": [
            "Add another INPUT parallelogram below firstName and label it 'INPUT lastName'.",
            "Connect the bottom dot of firstName to the top of the new shape.",
        ],
        "check": "The first three shapes run in order: START, INPUT firstName, INPUT lastName.",
    },
    "u4-flow-04": {
        "why": "The count is the last input so the program knows how many random characters to generate.",
        "hints": [
            "Add INPUT numChars and connect it after lastName.",
            "Drag from the bottom dot of lastName to the centre of the new shape.",
        ],
        "check": "The inputs are asked once, in order: first name, last name, count.",
    },
    "u4-flow-05": {
        "why": "A count like 'abc' cannot be compared with 5 to 15 as a number, so the program must reject it before the range check.",
        "hints": [
            "Add a Decision diamond labelled 'numChars is a whole number?'.",
            "Yes goes on to the range decision; No goes to an OUTPUT error shape.",
        ],
        "check": "A decision tests whether numChars is a whole number and routes No to an error OUTPUT.",
    },
    "u4-flow-06": {
        "why": "Returning to INPUT numChars keeps the first and last name. Returning to START would ask for them again.",
        "hints": [
            "Add an OUTPUT shape for the error message and connect the decision's No branch to it.",
            "Drag from the error OUTPUT's side dot back to the top of INPUT numChars.",
        ],
        "check": "The No error path loops back to INPUT numChars, not START.",
    },
    "u4-flow-07": {
        "why": "The paper fixes inclusive limits of 5 and 15, so the program must test both ends before generating anything.",
        "hints": [
            "Add a Decision diamond labelled 'numChars >= 5 AND numChars <= 15?'.",
            "Yes goes on to generate the target; No goes to a second error OUTPUT.",
        ],
        "check": "A range decision sits on the Yes path from the whole-number check.",
    },
    "u4-flow-08": {
        "why": "4 and 16 are whole numbers but outside 5 to 15, so they need their own message and retry to the count input.",
        "hints": [
            "Add the range error OUTPUT on the No branch of the range decision.",
            "Connect that OUTPUT back to INPUT numChars so only the count is asked again.",
        ],
        "check": "Both invalid-count paths return to INPUT numChars and keep the names.",
    },
    "u4-flow-09": {
        "why": "The brief requires a random group of characters, so the target is generated after validation rather than typed in by the user.",
        "hints": [
            "Add a Process rectangle on the Yes path: 'SET target = random group of numChars characters'.",
            "Connect it after the range decision.",
        ],
        "check": "A process generates exactly numChars random characters and stores them in target.",
    },
    "u4-flow-10": {
        "why": "The user must see the characters before the clock starts, otherwise the time spent reading them would count against the score.",
        "hints": [
            "Add an OUTPUT parallelogram labelled 'OUTPUT target'.",
            "Connect the generate process to it.",
        ],
        "check": "target is displayed before the timer starts.",
    },
    "u4-flow-11": {
        "why": "Timing starts after the target is visible, otherwise reading time would be included in the user's score.",
        "hints": [
            "Add a Process shape: 'SET startTime = current time'.",
            "Place it after OUTPUT target and before INPUT attempt.",
        ],
        "check": "startTime is recorded after the target is shown and before the attempt is typed.",
    },
    "u4-flow-12": {
        "why": "Only the user's typing should be timed, so INPUT attempt sits between the two clock readings.",
        "hints": [
            "Add an INPUT parallelogram labelled 'INPUT attempt'.",
            "Connect the start-clock process to it.",
        ],
        "check": "INPUT attempt is the only shape between the start and stop clock processes.",
    },
    "u4-flow-13": {
        "why": "Elapsed time is the difference between the two clock readings, so stopTime is read immediately after the attempt.",
        "hints": [
            "Add a Process shape: 'SET stopTime = current time' and 'SET elapsed = stopTime - startTime'.",
            "Connect INPUT attempt to it.",
        ],
        "check": "elapsed = stopTime - startTime is calculated after INPUT attempt.",
    },
    "u4-flow-14": {
        "why": "The comparison loop needs a starting score and position, otherwise the first match would add to an unknown total.",
        "hints": [
            "Add a Process shape: 'SET correct = 0, position = 1'.",
            "Place it after elapsed is calculated and before the loop decision.",
        ],
        "check": "correct starts at 0 and position starts at 1 before the loop.",
    },
    "u4-flow-15": {
        "why": "The loop must compare each position from 1 up to numChars and stop when position passes the end.",
        "hints": [
            "Add a Decision diamond labelled 'position <= numChars?'.",
            "Yes goes into the loop body to compare characters; No exits to the outputs.",
        ],
        "check": "A decision checks position <= numChars with Yes going to the comparison.",
    },
    "u4-flow-16": {
        "why": "Each position is either a match or a mismatch; only a match increases correct.",
        "hints": [
            "Add a Decision diamond: 'attempt[position] = target[position]?'.",
            "Yes goes to a process that adds 1 to correct; No goes to the position increment.",
        ],
        "check": "A match decision routes Yes to correct + 1 and No past it.",
    },
    "u4-flow-17": {
        "why": "Only a match increases correct, so the +1 happens on the Yes branch alone.",
        "hints": [
            "Add a Process shape on the Yes branch: 'SET correct = correct + 1'.",
            "Connect its output to the position increment.",
        ],
        "check": "The Yes branch adds 1 to correct.",
    },
    "u4-flow-18": {
        "why": "A mismatch must not change the score, but the loop still has to move on to the next position.",
        "hints": [
            "Connect the No branch of the match decision straight to 'SET position = position + 1'.",
            "Do not add 1 to correct on this branch.",
        ],
        "check": "The No branch skips correct + 1 and reaches the position increment.",
    },
    "u4-flow-19": {
        "why": "The increment happens after both branches so the loop always makes progress, whether the position matched or not.",
        "hints": [
            "Add a Process shape: 'SET position = position + 1' after both branches meet.",
            "Drag from its bottom dot back up to the loop decision.",
        ],
        "check": "position increases by 1 on both paths and the arrow returns to the loop decision.",
    },
    "u4-flow-20": {
        "why": "All five positions have been compared exactly once, so the loop decision takes its No exit to the outputs.",
        "hints": [
            "Connect the No branch of 'position <= numChars?' to the outputs process.",
            "Label the branch No if it is not labelled already.",
        ],
        "check": "The loop decision's No branch leads to the outputs.",
    },
    "u4-flow-21": {
        "why": "The brief requires all three values, not just the correct count, with labels so the user understands each one.",
        "hints": [
            "Add an OUTPUT parallelogram: 'OUTPUT full name, elapsed seconds, correct of numChars'.",
            "Connect the loop exit to it.",
        ],
        "check": "All three required values are displayed with labels and units.",
    },
    "u4-flow-22": {
        "why": "Both retry arrows, the comparison branch, the position increment and the loop return all appear before END.",
        "hints": [
            "Add one End oval and connect the outputs to it.",
            "Check that every arrow has a destination and every path reaches END.",
        ],
        "check": "Every path finishes at a single END oval.",
    },
    # ------------------------------------------------------------------ pseudocode
    "u4-pseudo-01": {
        "why": "Names are only asked once; putting them before the validation loop means a rejected count never makes the user retype them.",
        "hints": [
            "Write START, then INPUT firstName and INPUT lastName.",
            "Keep the two INPUT lines at the top, before any loop.",
        ],
        "check": "START and both name INPUT lines appear once before the count is read.",
    },
    "u4-pseudo-02": {
        "why": "A REPEAT ... UNTIL loop asks the count again until it is valid without restarting the whole program.",
        "hints": [
            "Write REPEAT, then INPUT numChars on the next line.",
            "The UNTIL condition goes after the validation checks.",
        ],
        "check": "INPUT numChars sits inside a REPEAT loop, after the names.",
    },
    "u4-pseudo-03": {
        "why": "Testing the whole-number condition first stops text like 'abc' from being compared with numbers.",
        "hints": [
            "Write IF NOT isWholeNumber(numChars) THEN OUTPUT an error message ENDIF.",
            "The range check comes after this IF, not inside it.",
        ],
        "check": "A whole-number check outputs a clear message when it fails.",
    },
    "u4-pseudo-04": {
        "why": "The limits 5 and 15 are both included, so the invalid condition is numChars < 5 OR numChars > 15.",
        "hints": [
            "Write IF numChars < 5 OR numChars > 15 THEN OUTPUT a range message ENDIF.",
            "Use OR, not AND, because one failing limit is enough to reject the count.",
        ],
        "check": "The range test uses < 5 OR > 15 and prints a message for invalid counts.",
    },
    "u4-pseudo-05": {
        "why": "UNTIL repeats the loop while the count is invalid; when the condition is true the count is valid and execution moves on.",
        "hints": [
            "Write UNTIL isWholeNumber(numChars) AND numChars >= 5 AND numChars <= 15.",
            "The UNTIL line closes the REPEAT opened at step 2.",
        ],
        "check": "UNTIL is true only for whole numbers from 5 to 15 inclusive.",
    },
    "u4-pseudo-06": {
        "why": "The target is generated and shown before the clock starts so the user can read it first.",
        "hints": [
            "SET target = numChars random characters, then OUTPUT target.",
            "Keep both lines after the UNTIL line.",
        ],
        "check": "target is generated with exactly numChars characters and output before timing.",
    },
    "u4-pseudo-07": {
        "why": "startTime is read before the input and stopTime immediately after, so only typing time is measured.",
        "hints": [
            "SET startTime = CURRENT_TIME(), then INPUT attempt.",
            "Do not put anything else between the clock readings except the input.",
        ],
        "check": "startTime is set before INPUT attempt and stopTime is read straight after.",
    },
    "u4-pseudo-08": {
        "why": "Elapsed time is the difference between the two clock readings.",
        "hints": [
            "SET stopTime = CURRENT_TIME(), then SET elapsed = stopTime - startTime.",
            "Use a minus sign, not a plus.",
        ],
        "check": "elapsed = stopTime - startTime is calculated and later output.",
    },
    "u4-pseudo-09": {
        "why": "correct counts matches and position walks through each character, so both need known starting values.",
        "hints": [
            "SET correct = 0 and SET position = 1 before the WHILE loop.",
            "Use 1 for position because pseudocode positions start at 1.",
        ],
        "check": "correct = 0 and position = 1 are set before the loop.",
    },
    "u4-pseudo-10": {
        "why": "A WHILE loop checks the condition before each pass, so it stops as soon as position is greater than numChars.",
        "hints": [
            "Write WHILE position <= numChars DO.",
            "Remember to close it with ENDWHILE after the increment.",
        ],
        "check": "WHILE position <= numChars DO opens the comparison loop.",
    },
    "u4-pseudo-11": {
        "why": "Only a matching character increases correct; a mismatch leaves the score alone.",
        "hints": [
            "Write IF attempt[position] = target[position] THEN SET correct = correct + 1 ENDIF.",
            "Indent the SET line inside the IF.",
        ],
        "check": "An IF compares the two characters at position and adds 1 to correct only on a match.",
    },
    "u4-pseudo-12": {
        "why": "The increment must run on every pass, so it goes after ENDIF rather than inside the IF.",
        "hints": [
            "Write SET position = position + 1 after ENDIF.",
            "Check its indentation matches the IF, not the SET inside it.",
        ],
        "check": "position increases by 1 on both match and mismatch paths.",
    },
    "u4-pseudo-13": {
        "why": "ENDWHILE returns to the condition; once position is numChars + 1 the condition is false and the loop ends.",
        "hints": [
            "Write ENDWHILE at the same indentation as WHILE.",
            "The next line starts the outputs.",
        ],
        "check": "ENDWHILE closes the loop and execution continues to the outputs.",
    },
    "u4-pseudo-14": {
        "why": "The brief asks for all three outputs, with labels so the user understands each value.",
        "hints": [
            "Write three OUTPUT lines for full name, elapsed seconds and correct of numChars.",
            "Include labels and the word 'seconds'.",
        ],
        "check": "All three values are output with clear labels.",
    },
    "u4-pseudo-15": {
        "why": "END marks the single finish point of the algorithm.",
        "hints": [
            "Write END as the last line.",
            "No line should follow it.",
        ],
        "check": "END is the final line of the pseudocode.",
    },
    # ------------------------------------------------------------------ python
    "u4-code-01": {
        "why": "Constants at the top keep the inclusive limits in one place, so changing the 5–15 limits later means editing one line.",
        "hints": [
            "Import random and time, then set MIN_CHARS = 5 and MAX_CHARS = 15.",
            "Use uppercase names for constants by convention.",
        ],
        "check": "MIN_CHARS and MAX_CHARS are defined once at the top with values 5 and 15.",
    },
    "u4-code-02": {
        "why": "Names are validated separately so a blank name or a name containing digits is rejected before the program continues.",
        "hints": [
            "Write def validate_name(prompt) that loops until the input contains only letters, spaces, hyphens or apostrophes.",
            "Use a while True loop with return when the name is valid.",
        ],
        "check": "validate_name keeps asking until the name is valid and returns it.",
    },
    "u4-code-03": {
        "why": "int() raises ValueError for text like 'abc' or '5.5', so catching it prevents a crash and lets the loop ask again.",
        "hints": [
            "In read_character_count, wrap int(raw) in try/except ValueError.",
            "After conversion, check MIN_CHARS <= count <= MAX_CHARS and loop if not.",
        ],
        "check": "read_character_count rejects non-whole numbers and out-of-range counts without crashing.",
    },
    "u4-code-04": {
        "why": "random.choice picks characters unpredictably, which is what the brief's 'random group' requires.",
        "hints": [
            "Write def generate_target(count) returning ''.join(random.choice(LETTERS) for _ in range(count)).",
            "LETTERS can be string.ascii_uppercase.",
        ],
        "check": "generate_target(count) returns exactly count random uppercase letters.",
    },
    "u4-code-05": {
        "why": "Comparing character by character counts correct positions even when some characters are wrong.",
        "hints": [
            "Use zip(target, attempt) or index from 0 to the shorter length minus 1.",
            "Increment correct only when the two characters are equal.",
        ],
        "check": "count_correct('ABCDE', 'ABXDY') returns 3.",
    },
    "u4-code-06": {
        "why": "main() asks for each input once and passes the validated values to the other functions.",
        "hints": [
            "Call validate_name for the first and last name, then read_character_count().",
            "Store the results in first_name, last_name and count.",
        ],
        "check": "main() reads both names and the count once each.",
    },
    "u4-code-07": {
        "why": "The target must be printed before the clock starts so the user can read it first.",
        "hints": [
            "target = generate_target(count), then print the count and the target.",
            "Call generate_target after the count is validated.",
        ],
        "check": "The generated target is printed before perf_counter() is called.",
    },
    "u4-code-08": {
        "why": "start_time is read just before input() and stop_time just after, so only typing time is measured.",
        "hints": [
            "start_time = time.perf_counter(); attempt = input(...); stop_time = time.perf_counter().",
            "Keep the three lines adjacent.",
        ],
        "check": "perf_counter() is called immediately before and after the attempt input().",
    },
    "u4-code-09": {
        "why": "elapsed subtracts the two readings; correct uses the same count_correct function on target and attempt.",
        "hints": [
            "elapsed = stop_time - start_time, then correct = count_correct(target, attempt).",
            "Keep elapsed as a float and format it only when printing.",
        ],
        "check": "elapsed and correct are computed before the results are printed.",
    },
    "u4-code-10": {
        "why": "Clear labels and units make the three outputs meaningful to the user.",
        "hints": [
            "Print the full name, elapsed to 2 decimal places with 'seconds', and correct out of count.",
            "Use f-strings for readable formatting.",
        ],
        "check": "The output shows the full name, seconds taken and correct out of count.",
    },
    "u4-code-11": {
        "why": "The if __name__ == '__main__' guard runs main() when executed directly and lets tests import the functions safely.",
        "hints": [
            "Write if __name__ == '__main__': main() at the end.",
            "Then run the tests and save one real interactive run as evidence.",
        ],
        "check": "The guard is present and a real interactive run is saved as evidence.",
    },
    # ------------------------------------------------------------------ test plan
    "u4-test-01": {
        "why": "Starting with the count limits keeps every boundary value visible: 5 and 15 are accepted, 4 and 16 rejected.",
        "hints": [
            "Click + Lower boundary and + Upper boundary, or + Add row and type the values.",
            "Check the inclusive limits shown above the table: 5 to 15.",
        ],
        "check": "Rows exist for 4, 5, 15 and 16 with specific expected results.",
    },
    "u4-test-02": {
        "why": "Normal tests show the program works when everything is correct, and that partly wrong attempts still produce the right count.",
        "hints": [
            "Add a normal row where every character matches and another where some differ.",
            "For ABCDE vs ABXDY the expected count is 3 of 5.",
        ],
        "check": "Normal rows include a fully correct attempt and a partly incorrect attempt with a specific expected count.",
    },
    "u4-test-03": {
        "why": "Boundary tests target the exact endpoints where off-by-one errors hide.",
        "hints": [
            "Add rows for 4 (reject), 5 (accept), 15 (accept) and 16 (reject).",
            "State the exact message or accepted result in Expected Result.",
        ],
        "check": "All four boundary counts have rows with specific expected results.",
    },
    "u4-test-04": {
        "why": "Abnormal tests check the program rejects bad input gracefully instead of crashing.",
        "hints": [
            "Add rows for abc, 5.5, a blank first name, digits in a last name and a shorter attempt.",
            "Say what the program should output or do for each.",
        ],
        "check": "Abnormal rows cover non-numeric counts, invalid names and a short attempt.",
    },
    "u4-test-05": {
        "why": "The worked 7.5 seconds is an illustration, not evidence that you ran a test.",
        "hints": [
            "Leave the Actual Result column blank until you run the program.",
            "After a real run, copy the observed output exactly and record any fix and retest.",
        ],
        "check": "Actual Result is blank or filled only from real saved runs.",
    },
    # ------------------------------------------------------------------ evaluation
    "u4-eval-01": {
        "why": "A feature list is not an evaluation; each judgement needs evidence.",
        "hints": [
            "Name a requirement, cite a code line or test result, then say how well it is met.",
            "Use the sentence frame: requirement, evidence, judgement, effect on the user.",
        ],
        "check": "Each requirement judgement cites specific code or test evidence.",
    },
    "u4-eval-02": {
        "why": "Quality and performance need technical vocabulary and evidence, not adjectives like 'good'.",
        "hints": [
            "Mention helper functions, one pass over the characters and clear error messages.",
            "Link each claim to a line or test result.",
        ],
        "check": "The paragraph judges efficiency, robustness and readability with evidence.",
    },
    "u4-eval-03": {
        "why": "Conventions are choices; strong answers explain why they help someone maintaining the program.",
        "hints": [
            "Name snake_case, docstrings, comments and the constants MIN_CHARS and MAX_CHARS.",
            "Explain the benefit of each choice to a maintainer.",
        ],
        "check": "Named conventions are linked to a clear benefit.",
    },
    "u4-eval-04": {
        "why": "A fix is only evidenced by rerunning the failing case and a nearby regression case.",
        "hints": [
            "Describe the failing input, the cause, the change and the retest result.",
            "Use a real bug you found, not a made-up one.",
        ],
        "check": "A real change is recorded with cause and retest evidence.",
    },
    "u4-eval-05": {
        "why": "A strong evaluation acknowledges a real limitation instead of claiming perfection.",
        "hints": [
            "Name one genuine limitation, for example case-sensitive matching or a single attempt.",
            "Say how it affects the user and what you would improve next.",
        ],
        "check": "A limitation is stated with its user impact and a justified improvement.",
    },
}
