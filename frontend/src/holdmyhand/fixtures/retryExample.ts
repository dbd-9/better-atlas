/* Typed local fixture for the first HoldMyHand integration case.
 *
 * January 2026 Unit 4 · Typing speed and accuracy (31771H · W84476A)
 * Fixed, labelled demonstration data only:
 *   count 4 is rejected and the count prompt repeats with Ada / Lovelace retained,
 *   count 5 is accepted, target ABCDE is displayed, attempt ABXDY is entered,
 *   running matches are 1, 2, 2, 3, 3 and the final total is 3 of 5.
 * Also covers 4 then 4 waiting for a third count, and 16 then 15.
 *
 * Use this fixture for local browser/UI development before the backend is
 * running; contract tests compare it against the real API lesson payload.
 */
import type { HmFrame, HmPauseFor, HmStep } from '../types'
import retryFrames from './retryFrames.json' with { type: 'json' }

export interface RetryFlowNode {
  id: string
  type: 'start' | 'end' | 'input' | 'output' | 'process' | 'decision'
  label: string
  x: number
  y: number
  w: number
  h: number
}
export interface RetryFlowEdge {
  id: string
  from: string
  to: string
  label?: string
  fromSide?: string
  toSide?: string
}
export interface RetryPseudoLine {
  id: string
  indent: number
  text: string
  node: string
}

export const RETRY_LESSON_ID = 'u4-jan2026-typing'
export const RETRY_FLOWCHART_ACTIVITY_ID = 'u4-a1-flowchart'
export const RETRY_PSEUDOCODE_ACTIVITY_ID = 'u4-a2-pseudocode'
export const RETRY_MIN_CHARS = 5
export const RETRY_MAX_CHARS = 15

export const RETRY_FLOW: { nodes: RetryFlowNode[]; edges: RetryFlowEdge[] } = {
  nodes: [
    { id: 'start', type: 'start', label: "START", x: 365.0, y: 28.0, w: 150, h: 54 },
    { id: 'first', type: 'input', label: "INPUT firstName", x: 320.0, y: 158.0, w: 240, h: 58 },
    { id: 'last', type: 'input', label: "INPUT lastName", x: 320.0, y: 292.0, w: 240, h: 58 },
    { id: 'count', type: 'input', label: "INPUT numChars", x: 320.0, y: 426.0, w: 240, h: 58 },
    { id: 'num_dec', type: 'decision', label: "Is numChars a whole number?", x: 280.0, y: 560.0, w: 320, h: 92 },
    { id: 'num_err', type: 'output', label: "OUTPUT \"Enter a whole number\"", x: 745.0, y: 570.0, w: 270, h: 72 },
    { id: 'range_dec', type: 'decision', label: "Is 5 <= numChars <= 15?", x: 270.0, y: 728.0, w: 340, h: 96 },
    { id: 'range_err', type: 'output', label: "OUTPUT \"Enter 5 to 15\"", x: 745.0, y: 740.0, w: 270, h: 72 },
    { id: 'generate', type: 'process', label: "target = generate numChars random characters", x: 240.0, y: 900.0, w: 400, h: 70 },
    { id: 'show', type: 'output', label: "OUTPUT target", x: 320.0, y: 1046.0, w: 240, h: 58 },
    { id: 'start_timer', type: 'process', label: "startTime = current time", x: 270.0, y: 1180.0, w: 340, h: 62 },
    { id: 'attempt', type: 'input', label: "INPUT attempt", x: 320.0, y: 1318.0, w: 240, h: 58 },
    { id: 'stop_timer', type: 'process', label: "stopTime = current time; elapsed = stopTime - startTime", x: 220.0, y: 1452.0, w: 440, h: 72 },
    { id: 'init', type: 'process', label: "correct = 0; position = 1", x: 250.0, y: 1600.0, w: 380, h: 62 },
    { id: 'loop_dec', type: 'decision', label: "position <= numChars?", x: 260.0, y: 1741.0, w: 360, h: 92 },
    { id: 'match_dec', type: 'decision', label: "attempt[position] = target[position]?", x: 700.0, y: 1738.0, w: 360, h: 98 },
    { id: 'inc_correct', type: 'process', label: "correct = correct + 1", x: 740.0, y: 1912.0, w: 280, h: 60 },
    { id: 'inc_pos', type: 'process', label: "position = position + 1", x: 740.0, y: 2048.0, w: 280, h: 60 },
    { id: 'out', type: 'output', label: "OUTPUT fullName, elapsed seconds, correct", x: 190.0, y: 2184.0, w: 500, h: 76 },
    { id: 'end', type: 'end', label: "END", x: 365.0, y: 2336.0, w: 150, h: 54 },
  ],
  edges: [
    { id: 'e1', from: 'start', to: 'first', fromSide: 'bottom', toSide: 'top' },
    { id: 'e2', from: 'first', to: 'last', fromSide: 'bottom', toSide: 'top' },
    { id: 'e3', from: 'last', to: 'count', fromSide: 'bottom', toSide: 'top' },
    { id: 'e4', from: 'count', to: 'num_dec', fromSide: 'bottom', toSide: 'top' },
    { id: 'e5', from: 'num_dec', to: 'range_dec', label: "Yes", fromSide: 'bottom', toSide: 'top' },
    { id: 'e6', from: 'num_dec', to: 'num_err', label: "No", fromSide: 'right', toSide: 'left' },
    { id: 'e7', from: 'num_err', to: 'count', label: "retry", fromSide: 'top', toSide: 'right' },
    { id: 'e8', from: 'range_dec', to: 'generate', label: "Yes", fromSide: 'bottom', toSide: 'top' },
    { id: 'e9', from: 'range_dec', to: 'range_err', label: "No", fromSide: 'right', toSide: 'left' },
    { id: 'e10', from: 'range_err', to: 'count', label: "retry", fromSide: 'top', toSide: 'right' },
    { id: 'e11', from: 'generate', to: 'show', fromSide: 'bottom', toSide: 'top' },
    { id: 'e12', from: 'show', to: 'start_timer', fromSide: 'bottom', toSide: 'top' },
    { id: 'e13', from: 'start_timer', to: 'attempt', fromSide: 'bottom', toSide: 'top' },
    { id: 'e14', from: 'attempt', to: 'stop_timer', fromSide: 'bottom', toSide: 'top' },
    { id: 'e15', from: 'stop_timer', to: 'init', fromSide: 'bottom', toSide: 'top' },
    { id: 'e16', from: 'init', to: 'loop_dec', fromSide: 'bottom', toSide: 'top' },
    { id: 'e17', from: 'loop_dec', to: 'match_dec', label: "Yes", fromSide: 'right', toSide: 'left' },
    { id: 'e18', from: 'loop_dec', to: 'out', label: "No", fromSide: 'right', toSide: 'right' },
    { id: 'e19', from: 'match_dec', to: 'inc_correct', label: "Yes", fromSide: 'bottom', toSide: 'top' },
    { id: 'e20', from: 'match_dec', to: 'inc_pos', label: "No", fromSide: 'right', toSide: 'right' },
    { id: 'e21', from: 'inc_correct', to: 'inc_pos', fromSide: 'bottom', toSide: 'top' },
    { id: 'e22', from: 'inc_pos', to: 'loop_dec', label: "loop", fromSide: 'left', toSide: 'bottom' },
    { id: 'e23', from: 'out', to: 'end', fromSide: 'bottom', toSide: 'top' },
  ],
}

export const RETRY_PSEUDOCODE: RetryPseudoLine[] = [
  { id: 'p_start', indent: 0, text: 'START', node: 'start' },
  { id: 'p_first', indent: 0, text: 'INPUT firstName', node: 'first' },
  { id: 'p_last', indent: 0, text: 'INPUT lastName', node: 'last' },
  { id: 'p_input_count', indent: 0, text: 'REPEAT', node: 'count' },
  { id: 'p_input_count_2', indent: 1, text: 'INPUT numChars', node: 'count' },
  { id: 'p_check_number', indent: 1, text: 'IF NOT isWholeNumber(numChars) THEN', node: 'num_dec' },
  { id: 'p_error_number', indent: 2, text: 'OUTPUT "Enter a whole number"', node: 'num_err' },
  { id: 'p_check_range', indent: 1, text: 'ELSE IF numChars < 5 OR numChars > 15 THEN', node: 'range_dec' },
  { id: 'p_error_range', indent: 2, text: 'OUTPUT "Enter a number from 5 to 15"', node: 'range_err' },
  { id: 'p_check_end', indent: 1, text: 'ENDIF', node: 'range_dec' },
  { id: 'p_until', indent: 0, text: 'UNTIL isWholeNumber(numChars) AND numChars >= 5 AND numChars <= 15', node: 'range_dec' },
  { id: 'p_generate', indent: 0, text: 'SET target = GENERATE_RANDOM_CHARACTERS(numChars)', node: 'generate' },
  { id: 'p_show_target', indent: 0, text: 'OUTPUT target', node: 'show' },
  { id: 'p_start_timer', indent: 0, text: 'SET startTime = CURRENT_TIME()', node: 'start_timer' },
  { id: 'p_input_attempt', indent: 0, text: 'INPUT attempt', node: 'attempt' },
  { id: 'p_stop_timer', indent: 0, text: 'SET stopTime = CURRENT_TIME()', node: 'stop_timer' },
  { id: 'p_elapsed', indent: 0, text: 'SET elapsed = stopTime - startTime', node: 'stop_timer' },
  { id: 'p_init', indent: 0, text: 'SET correct = 0', node: 'init' },
  { id: 'p_init_pos', indent: 0, text: 'SET position = 1', node: 'init' },
  { id: 'p_loop', indent: 0, text: 'WHILE position <= numChars DO', node: 'loop_dec' },
  { id: 'p_compare', indent: 1, text: 'IF attempt[position] = target[position] THEN', node: 'match_dec' },
  { id: 'p_inc_correct', indent: 2, text: 'SET correct = correct + 1', node: 'inc_correct' },
  { id: 'p_compare_end', indent: 1, text: 'ENDIF', node: 'match_dec' },
  { id: 'p_inc_pos', indent: 1, text: 'SET position = position + 1', node: 'inc_pos' },
  { id: 'p_loop_end', indent: 0, text: 'ENDWHILE', node: 'loop_dec' },
  { id: 'p_output_name', indent: 0, text: 'OUTPUT firstName, " ", lastName', node: 'out' },
  { id: 'p_output_time', indent: 0, text: 'OUTPUT elapsed, " seconds"', node: 'out' },
  { id: 'p_output_correct', indent: 0, text: 'OUTPUT correct, " of ", numChars', node: 'out' },
  { id: 'p_end', indent: 0, text: 'END', node: 'end' },
]

/** Fixed, labelled demonstration values for the retry example. */
export const RETRY_EXAMPLE = {
  lessonId: RETRY_LESSON_ID,
  flowchartActivityId: RETRY_FLOWCHART_ACTIVITY_ID,
  pseudocodeActivityId: RETRY_PSEUDOCODE_ACTIVITY_ID,
  inputs: {
    firstName: 'Ada',
    lastName: 'Lovelace',
    counts: ['4', '5'],
    attempt: 'ABXDY',
    target: 'ABCDE',
  },
  prompts: {
    count: 'Enter number of characters (5-15): ',
    attempt: 'Start typing: ',
  },
  expected: {
    /** The first count is rejected with a message naming 5 to 15, then the prompt repeats. */
    rejectedFirstCount: '4',
    rejectedMessage: 'Error: Enter 5 to 15',
    acceptedCount: '5',
    /** Target displayed by the program, never the literal word "target". */
    target: 'ABCDE',
    /** Running correct count after comparing positions 1..5 of ABXDY against ABCDE. */
    correctRunning: [1, 2, 2, 3, 3],
    correctTotal: 3,
    /** Flowchart outputs: the range error, target display, then final outputs. */
    flowchartOutputs: ['Error: Enter 5 to 15', 'ABCDE', 'Ada Lovelace', '7.5 seconds', '3 of 5'],
    /** Pseudocode outputs: the range error, target display, then three final outputs. */
    pseudocodeOutputs: ['Error: Enter a number from 5 to 15', 'ABCDE', 'Ada Lovelace', '7.5 seconds', '3 of 5'],
  },
} as const

/** Second integration case: 4 then 4 pauses at the count prompt for a third input. */
export const RETRY_WAIT_4_4 = {
  inputs: { counts: ['4', '4'] },
  waitingFlowNode: 'count',
  waitingPseudoLine: 'p_input_count_2',
  nextValue: '5',
} as const

/** Third integration case: 16 then 16 then 15 (upper boundary). */
export const RETRY_UPPER_16_16_15 = {
  inputs: { counts: ['16', '16', '15'], attempt: 'ABCDEFGHIJKLMNO', target: 'ABCDEFGHIJKLMNO' },
  correctTotal: 15,
} as const

/** Flowchart teaching frames exported from the reviewed backend pack; contract tests keep both in sync. */
export interface RetryFrame {
  id: string
  title: string
  requirement_ids: string[]
  pause_for?: HmPauseFor
  frame: HmFrame
}
export const RETRY_FRAMES: RetryFrame[] = retryFrames as RetryFrame[]

export type RetryStep = HmStep
