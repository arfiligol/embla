local MATHJAX_V4 = "https://cdn.jsdelivr.net/npm/mathjax@4.0.0/tex-chtml.js"

local function escape_html(text)
  return (text:gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;"):gsub('"', "&quot;"))
end

function Meta(_meta)
  quarto.doc.include_text("in-header", '<script defer src="' .. MATHJAX_V4 .. '"></script>')
end

-- Run after Quarto's filter so native equation references keep their anchors and numbers.
-- Reveal's legacy math plugin is disabled by html-math-method: plain; the pinned MathJax
-- 4 component then typesets the original TeX delimiters directly.
function Math(math)
  local display = math.mathtype == "DisplayMath"
  local start = display and "\\[" or "\\("
  local stop = display and "\\]" or "\\)"
  local class = display and "math display" or "math inline"
  return pandoc.RawInline("html", '<span class="' .. class .. '">' .. start .. escape_html(math.text) .. stop .. '</span>')
end
