"""Handwritten counterexamples for the offline checker. No model or game access."""
from .verify import verify


def check():
    cases=[
        ('levels','levels.js','function levels(){return [1].filter(function(){return false})}', 'count'),
        ('levels','levels.js','function levels(){return Function("return []")()}', 'offline_js'),
        ('levels','levels.js','function levels(){return []}', 'count'),
        ('levels','levels.js',"""function levels(){
          const rows=['#######','#C---O#','#-P---#','#-----#','#-----#','#-----#','#######'];
          return [rows,rows,rows,rows];
        }""",'unsolvable_0'),
        ('rules','rules.js','function loadLevel(){return {moves:0}} function move(s){return s}', 'initial'),
        ('page','index.html','<html><body><button id="undo">Undo</button></body></html>','script_order'),
        ('levels','levels.js','function levels(){fetch("/");return []}', 'offline_js')
    ]
    for key,name,text,expected in cases:
        result=verify(key,{name:text})
        if len(result)!=1 or result[0]['rule']!=expected:
            raise ValueError('Expected rejection: '+expected)
    print(len(cases),'invalid fixtures rejected')


if __name__=='__main__':
    check()
