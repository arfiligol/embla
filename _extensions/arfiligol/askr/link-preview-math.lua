local summary_math = pandoc.WriterOptions({html_math_method = 'mathml'})

function Div(div)
  if not quarto.doc.is_format('html:js') or not div.classes:includes('askr-link-summary') then
    return
  end
  return div:walk({
    Math = function(math)
      local formula = pandoc.Pandoc({pandoc.Plain({math})})
      return pandoc.RawInline('html', pandoc.write(formula, 'html5', summary_math))
    end
  })
end
