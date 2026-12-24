// Plain-English teaching notes for pseudocode walkthroughs.
// Turns each line into an explanation a student can follow, using the wording
// of the Main Student Book (what the statement does, why it is written that
// way, and what would go wrong without it).

export type LineNote = {
  line: number
  code: string
  meaning: string
  kind: 'start' | 'end' | 'input' | 'output' | 'set' | 'loop' | 'branch' | 'other'
}

const WORD_REPLACEMENTS: [RegExp, string][] = [
  [/\bcheckIn\b/g, 'check-in date'], [/\bcheckOut\b/g, 'check-out date'],
  [/\bfirstName\b/g, 'first name'], [/\blastName\b/g, 'last name'],
  [/\bnumChars\b/g, 'numChars'], [/\bstartTime\b/g, 'startTime'], [/\bstopTime\b/g, 'stopTime'],
]

function prettyIdent(raw: string): string {
  let out = raw.trim()
  for (const [re, rep] of WORD_REPLACEMENTS) out = out.replace(re, rep)
  out = out.replace(/\./g, ' ')
  return out
}

function prettyExpr(expr: string): string {
  let out = expr.trim()
  // Replace known function calls first.
  out = out.replace(/\b(isWholeNumber|validDates|validDate|nights|GENERATE_RANDOM_CHARACTERS|RANDOM_CHARACTERS|CURRENT_TIME|isNumber|isInteger|isValidRoom|capacity)\(([^()]*)\)/g, (m, name, args) => {
    const clean = args.split(',').map((x: string) => prettyIdent(x)).join(', ')
    const table: Record<string, string> = {
      isWholeNumber: `${clean} is a whole number`,
      validDates: `validDates(${clean})`,
      validDate: `${clean} is a real calendar date`,
      nights: `nights(${clean})`,
      GENERATE_RANDOM_CHARACTERS: `a group of ${clean} random characters`,
      RANDOM_CHARACTERS: `a group of ${clean} random characters`,
      CURRENT_TIME: `the current time`,
      isNumber: `${clean} is a number`,
      isInteger: `${clean} is a whole number`,
      isValidRoom: `${clean} is a valid room code`,
      capacity: `the capacity of ${clean}`,
    }
    return table[name] || `${name.replace(/_/g, ' ')}(${clean})`
  })
  // validDates(a, b) helper
  out = out.replace(/validDates\(([^,]+), ([^)]+)\)/g, (_m, a, b) => `${a} and ${b} are real calendar dates in YYYY-MM-DD format`)
  out = out.replace(/\bcheckOut\b/g, 'checkOut').replace(/\bcheckIn\b/g, 'checkIn')
  // Comparisons with readable wording.
  out = out.replace(/(\w+)\s*<=\s*(\w+)/g, (m, a, b) => `(${prettyIdent(a)} is less than or equal to ${prettyIdent(b)})`)
  out = out.replace(/(\w+)\s*>=\s*(\w+)/g, (m, a, b) => `(${prettyIdent(a)} is greater than or equal to ${prettyIdent(b)})`)
  out = out.replace(/(\w+)\s*<\s*(\w+)/g, (m, a, b) => `(${prettyIdent(a)} is less than ${prettyIdent(b)})`)
  out = out.replace(/(\w+)\s*>\s*(\w+)/g, (m, a, b) => `(${prettyIdent(a)} is greater than ${prettyIdent(b)})`)
  out = out.replace(/\s*=\s*/g, ' is equal to ')
  return out.replace(/\s+/g, ' ').trim()
}

function conditionWords(cond: string): string {
  let out = cond.trim()
  // Handle common domain conditions explicitly before the generic translator.
  const rules: [RegExp, string | ((...args: any[]) => string)][] = [
    [/\bNOT\s+validDates\(\s*([\w]+)\s*,\s*([\w]+)\s*\)/g, 'the two dates are not both real calendar dates'],
    [/\bvalidDates\(\s*([\w]+)\s*,\s*([\w]+)\s*\)/g, 'both dates are real calendar dates'],
    [/\bcheckOut\s*<=\s*checkIn\b/g, 'check-out is on or before check-in'],
    [/\bcheckIn\s*>=\s*checkOut\b/g, 'check-in is on or after check-out'],
    [/\bnights\(\s*checkIn\s*,\s*checkOut\s*\)\s*>\s*(\d+)/g, (_m, n) => `the stay is longer than ${n} nights`],
    [/\bnights\(\s*checkOut\s*,\s*checkIn\s*\)/g, 'the nights between the two dates'],
    [/\bNOT\s+isWholeNumber\(\s*([\w]+)\s*\)/g, (_m, a) => `${prettyIdent(a)} is not a whole number`],
    [/\bisWholeNumber\(\s*([\w]+)\s*\)/g, (_m, a) => `${prettyIdent(a)} is a whole number`],
    [/\badults\s*<\s*1\b/g, 'adults is below 1'],
    [/\badults\s*>\s*4\b/g, 'adults is above 4'],
    [/\bchildren\s*<\s*0\b/g, 'children is below 0'],
    [/\bchildren\s*>\s*4\b/g, 'children is above 4'],
    [/\bguests\s*>\s*(?:room\.)?capacity\b/g, 'the number of guests is greater than the room capacity'],
    [/\bNOT\s+isValidRoom\(([^)]+)\)/g, (_m, a) => `${prettyIdent(a)} is not one of the allowed room codes`],
    [/\bNOT\s+validDate\(([^)]+)\)/g, (_m, a) => `${prettyIdent(a)} is not a real calendar date`],
    [/\bcategory\s+not\s+in\s+("?\w+"?\s*,\s*)*"?\w+"?/gi, 'the room category is not one of the allowed codes'],
    [/\bNOT\s+isWholeNumber\b/g, 'the value is not a whole number'],
    [/\bguests\s*<=\s*0\b/g, 'guests is zero or less'],
    [/\bguests\s*>\s*\d+\b/g, 'guests is above the room capacity'],
    [/\bnumChars\s*<\s*(\d+)/g, (_m, n) => `numChars is below ${n}`],
    [/\bnumChars\s*>\s*(\d+)/g, (_m, n) => `numChars is above ${n}`],
    [/\bposition\s*<=\s*numChars\b/g, 'position is still within numChars'],
    [/\bposition\s*>\s*numChars\b/g, 'every position has been checked'],
    [/\battempt\[([^\]]+)\]\s*=\s*target\[([^\]]+)\]/g, (_m, a, b) => `the typed character at ${prettyIdent(a)} equals the target character at ${prettyIdent(b)}`],
    [/\battempt\s*(?:is|=)\s*target\b/g, 'the attempt exactly matches the target'],
    [/\bposition\s*<=\s*\w+/g, 'there are still positions left to compare'],
  ]
  let touched = false
  for (const [re, rep] of rules) {
    if (re.test(out)) {
      out = out.replace(re, rep as any)
      touched = true
    }
  }
  // Split top-level OR / AND so each condition reads as a sentence.
  const parts = out.split(/\s+OR\s+/i).map(p => p.trim()).filter(Boolean)
  if (parts.length > 1) {
    const readable = parts.map(p => conditionWordsSoft(p)).join('; or ')
    return readable
  }
  if (/\s+AND\s+/i.test(out)) {
    const partsAnd = out.split(/\s+AND\s+/i).map(p => p.trim()).filter(Boolean)
    return partsAnd.map(p => conditionWordsSoft(p)).join('; and ')
  }
  return touched ? out : conditionWordsSoft(out)
}

function conditionWordsSoft(cond: string): string {
  let out = cond.trim()
  if (/^NOT\s+/i.test(out)) return `it is not true that ${conditionWordsSoft(out.replace(/^NOT\s+/i, ''))}`
  if (/^[a-z][A-Za-z0-9_]*$/i.test(out) || /^(check|num|position|guests|adults|children|nights|target|attempt)/i.test(out)) return out
  try {
    return prettyExpr(out)
  } catch {
    return out
  }
}

function outputText(raw: string): string {
  const m = raw.match(/^(["“'])(.*)\1$/)
  return m ? m[2] : raw.trim()
}

export function explainPseudocodeLine(line: { text: string; indent?: number }, lineNumber = 0): LineNote {
  const code = line.text
  const t = code.trim()
  const upper = t.toUpperCase()
  const base = { line: lineNumber, code }
  if (!t) return { ...base, meaning: 'A blank line separating parts of the algorithm. It does not run.', kind: 'other' }
  if (/^START\b|^BEGIN\b/.test(upper)) return { ...base, meaning: 'START marks where the algorithm begins. Every arrow in the matching flowchart leaves this point.', kind: 'start' }
  if (/^END\b/.test(upper)) return { ...base, meaning: 'END marks the single finish point. Execution stops once it reaches here.', kind: 'end' }
  if (/^INPUT\b/.test(upper)) {
    const vars = t.replace(/^INPUT\s+/i, '')
    return { ...base, meaning: `Ask the user to enter ${prettyExpr(vars)} and store the answer(s) in ${vars.replace(/\s*,\s*/g, ', ')}. The program waits here until the user types something.`, kind: 'input' }
  }
  if (/^OUTPUT\b|^PRINT\b|^DISPLAY\b/.test(upper)) {
    const raw = t.replace(/^(OUTPUT|PRINT|DISPLAY)\s+/i, '')
    const isMsg = /^["“']/.test(raw)
    if (isMsg) {
      const msg = outputText(raw.split(/\s*,\s*/)[0])
      const rest = raw.split(/\s*,\s*/).slice(1).join(', ')
      return { ...base, meaning: `Display the message “${msg}” on screen${rest ? `, together with ${prettyExpr(rest)}` : ''}. The user sees this exact wording, so it needs to tell them what to do next.`, kind: 'output' }
    }
    return { ...base, meaning: `Display ${prettyExpr(raw)} on screen so the user can read the result.`, kind: 'output' }
  }
  if (/^SET\b/.test(upper)) {
    const expr = t.replace(/^SET\s+/i, '')
    const eq = expr.match(/^([A-Za-z_][\w\[\]\.]*)\s*=\s*(.+)$/)
    if (eq) {
      const lhs = eq[1]; const rhs = eq[2]
      if (/\bGENERATE_RANDOM_CHARACTERS\(|\bRANDOM_CHARACTERS\(/.test(rhs)) return { ...base, meaning: `Generate ${prettyExpr(rhs)} and store the result in ${lhs}. The target is created fresh at this point, not typed by the user.`, kind: 'set' }
      return { ...base, meaning: `Calculate ${prettyExpr(rhs)} and store the result in ${lhs}. Do this once, here, before the value is used later.`, kind: 'set' }
    }
    return { ...base, meaning: `Store a value: ${prettyExpr(expr)}.`, kind: 'set' }
  }
  if (/^WHILE\b/.test(upper)) {
    const cond = t.replace(/^WHILE\s+/i, '').replace(/\s+DO\s*$/i, '')
    const readable = conditionWords(cond)
    const multi = / OR /i.test(cond) || / AND /i.test(cond)
    return { ...base, meaning: `Check the loop condition before each pass: repeat the indented lines while ${readable}${multi ? ' (every part is evaluated: the whole condition is true if ' + (/ OR /i.test(cond) ? 'any one part is true' : 'all parts are true') + ')' : ''}. When the condition is false, skip the loop body and continue after ENDWHILE.`, kind: 'loop' }
  }
  if (/^ENDWHILE\b|^END WHILE\b/.test(upper)) return { ...base, meaning: 'ENDWHILE sends execution back to the matching WHILE so the condition is checked again. Once the condition is false, execution continues on the line after this one.', kind: 'loop' }
  if (/^REPEAT\b/.test(upper)) return { ...base, meaning: 'REPEAT opens a loop whose body always runs once before the condition is tested at the bottom.', kind: 'loop' }
  if (/^UNTIL\b/.test(upper)) {
    const cond = t.replace(/^UNTIL\s+/i, '')
    return { ...base, meaning: `Check the stopping condition after each pass: go back to the matching REPEAT while this is false. Stop and move on once ${conditionWords(cond)} is true.`, kind: 'loop' }
  }
  if (/^(ELSE\s+)?IF\b/.test(upper)) {
    const negated = /^IF\s+NOT\b/i.test(t)
    const cond = t.replace(/^(ELSE\s+)?IF\s+/i, '').replace(/\s+THEN\s*$/i, '').replace(/^NOT\s+/i, '')
    const readable = conditionWords(negated ? `NOT ${cond}` : cond)
    const prefix = /^ELSE\s+IF\b/i.test(upper) ? 'Otherwise (when earlier IF tests were false), check' : 'Decision: check whether'
    return { ...base, meaning: `${prefix} ${readable}. If that is true, run the indented lines below; if it is false, skip them and continue at the next ELSE, ELSE IF or ENDIF.`, kind: 'branch' }
  }
  if (/^ELSE\b/.test(upper)) return { ...base, meaning: 'ELSE means "in every other case": run the indented lines when the IF condition was false.', kind: 'branch' }
  if (/^ENDIF\b|^END IF\b/.test(upper)) return { ...base, meaning: 'ENDIF closes the IF block. Execution continues with the next line after the whole IF.', kind: 'branch' }
  if (/^RETURN\b/.test(upper)) return { ...base, meaning: `Return ${prettyExpr(t.replace(/^RETURN\s+/i, ''))} to the line that called this function or module.`, kind: 'other' }
  if (/^CALL\b/.test(upper)) return { ...base, meaning: `Run the named subprogram: ${t.replace(/^CALL\s+/i, '')}.`, kind: 'other' }
  // Unknown statement: keep it close to the original, but explain what kind of instruction it is.
  return { ...base, meaning: `Instruction: ${prettyExpr(t)}. Trace it with sample values to see what it changes.`, kind: 'other' }
}

export function explainRange(lines: { text: string }[], fromLine: number, toLine: number): LineNote[] {
  const out: LineNote[] = []
  for (let i = Math.max(0, fromLine - 1); i < Math.min(lines.length, toLine); i++) {
    out.push(explainPseudocodeLine(lines[i], i + 1))
  }
  return out
}

export function summarizeStepNotes(notes: LineNote[]): { kinds: string[]; title: string } {
  const kinds = Array.from(new Set(notes.map(n => n.kind).filter(k => k !== 'other' && k !== 'start' && k !== 'end')))
  const title = kinds.length ? kinds.join(' · ') : 'statement'
  return { kinds, title }
}
