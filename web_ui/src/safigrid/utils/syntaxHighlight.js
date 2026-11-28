/* Simple JSX syntax highlighter - no external deps */
/* Dark: mimics VS Code Dark+, Light: light-friendly palette */

const darkColors = {
  keyword: '#c586c0',
  string: '#ce9178',
  number: '#b5cea8',
  tag: '#569cd6',
  tagPunct: '#808080',
  attr: '#9cdcfe',
  value: '#ce9178',
  comment: '#6a9955',
  plain: '#d4d4d4',
  component: '#4ec9b0',
  punctuation: '#d4d4d4',
  boolean: '#569cd6',
  function: '#dcdcaa',
  className: '#4ec9b0',
}

const lightColors = {
  keyword: '#af00db',
  string: '#a31515',
  number: '#098658',
  tag: '#800000',
  tagPunct: '#808080',
  attr: '#e50075',
  value: '#a31515',
  comment: '#008000',
  plain: '#1e1e1e',
  component: '#267f99',
  punctuation: '#1e1e1e',
  boolean: '#0000ff',
  function: '#795e26',
  className: '#267f99',
}

function getColors(dark) { return dark ? darkColors : lightColors }

function escapeHtml(str) {
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function highlightJsx(code, dark = true) {
  const C = getColors(dark)
  const lines = code.split('\n')
  return lines.map(line => {
    let html = ''
    let i = 0

    while (i < line.length) {
      // Comments
      if (line[i] === '/' && line[i + 1] === '/') {
        html += `<span style="color:${C.comment}">${escapeHtml(line.slice(i))}</span>`
        break
      }
      if (line[i] === '/' && line[i + 1] === '*') {
        const end = line.indexOf('*/', i + 2)
        if (end !== -1) {
          html += `<span style="color:${C.comment}">${escapeHtml(line.slice(i, end + 2))}</span>`
          i = end + 2
          continue
        }
      }

      // Strings
      const stringMatch = line.slice(i).match(/^("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)/)
      if (stringMatch) {
        html += `<span style="color:${C.string}">${escapeHtml(stringMatch[1])}</span>`
        i += stringMatch[1].length
        continue
      }

      // Numbers
      const numMatch = line.slice(i).match(/^(\b\d+(?:\.\d+)?\b)/)
      if (numMatch && (i === 0 || /[\s=(\-,:;]/.test(line[i - 1]))) {
        html += `<span style="color:${C.number}">${numMatch[1]}</span>`
        i += numMatch[1].length
        continue
      }

      // Booleans & null
      const boolMatch = line.slice(i).match(/^(\b(?:true|false|null|undefined)\b)/)
      if (boolMatch) {
        html += `<span style="color:${C.boolean}">${boolMatch[1]}</span>`
        i += boolMatch[1].length
        continue
      }

      // JSX tags: </Tag> or <Tag>
      const closeTag = line.slice(i).match(/^(<\/)([A-Z][\w.]*)(>)/)
      if (closeTag) {
        html += `<span style="color:${C.tagPunct}">&lt;/</span>`
        html += `<span style="color:${C.component}">${closeTag[2]}</span>`
        html += `<span style="color:${C.tagPunct}">&gt;</span>`
        i += closeTag[0].length
        continue
      }

      const selfCloseTag = line.slice(i).match(/^(<)([A-Z][\w.]*)(\s)/)
      if (selfCloseTag) {
        html += `<span style="color:${C.tagPunct}">&lt;</span>`
        html += `<span style="color:${C.component}">${selfCloseTag[2]}</span>`
        html += `<span style="color:${C.plain}"> </span>`
        i += selfCloseTag[0].length
        continue
      }

      const openTag = line.slice(i).match(/^(<)([A-Z][\w.]*)(>)/)
      if (openTag) {
        html += `<span style="color:${C.tagPunct}">&lt;</span>`
        html += `<span style="color:${C.component}">${openTag[2]}</span>`
        html += `<span style="color:${C.tagPunct}">&gt;</span>`
        i += openTag[0].length
        continue
      }

      // Self-closing: />
      if (line[i] === '/' && i + 1 < line.length && line[i + 1] === '>') {
        html += `<span style="color:${C.tagPunct}">/&gt;</span>`
        i += 2
        continue
      }

      // HTML-like tags (lowercase: div, span, etc)
      const htmlTag = line.slice(i).match(/^(<\/?)([a-z][\w]*)([\s>])/)
      if (htmlTag) {
        html += `<span style="color:${C.tagPunct}">${escapeHtml(htmlTag[1])}</span>`
        html += `<span style="color:${C.tag}">${htmlTag[2]}</span>`
        if (htmlTag[3] === '>') {
          html += `<span style="color:${C.tagPunct}">&gt;</span>`
        } else {
          html += escapeHtml(htmlTag[3])
        }
        i += htmlTag[0].length
        continue
      }

      // JSX attributes name= or name={ or name
      const attrMatch = line.slice(i).match(/^(\b(?:[a-z_$][\w]*)\b)(=|\s|$|(?=[/}>]))/)
      if (attrMatch && i > 0 && /[\s]/.test(line[i - 1] || ' ')) {
        html += `<span style="color:${C.attr}">${attrMatch[1]}</span>`
        i += attrMatch[1].length
        continue
      }

      // Keywords
      const kwMatch = line.slice(i).match(/^(\b(?:import|export|from|return|const|let|var|function|if|else|for|while|do|switch|case|break|continue|new|delete|typeof|instanceof|class|extends|super|this|async|await|yield|try|catch|finally|throw|in|of)\b)/)
      if (kwMatch) {
        html += `<span style="color:${C.keyword}">${kwMatch[1]}</span>`
        i += kwMatch[1].length
        continue
      }

      // Function calls: word(
      const fnMatch = line.slice(i).match(/^(\b[\w$]+)(\()/)
      if (fnMatch) {
        html += `<span style="color:${C.function}">${fnMatch[1]}</span>`
        html += `<span style="color:${C.punctuation}">(</span>`
        i += fnMatch[0].length
        continue
      }

      // JSX expression: { }
      if (line[i] === '{' || line[i] === '}') {
        html += `<span style="color:${C.punctuation}">${line[i]}</span>`
        i++
        continue
      }

      // Default: plain text
      html += escapeHtml(line[i])
      i++
    }

    return html
  })
}

export function highlightCode(code, language = 'jsx', dark = true) {
  if (language === 'jsx' || language === 'js') {
    return highlightJsx(code, dark)
  }
  return code.split('\n').map(escapeHtml)
}
