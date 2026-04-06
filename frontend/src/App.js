import React, { useState, useEffect } from 'react';
import axios from 'axios';
import * as monaco from 'monaco-editor';
import './App.css';

function App() {
  const [editor, setEditor] = useState(null);
  const [output, setOutput] = useState('');
  const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

  useEffect(() => {
    const container = document.getElementById('editor');
    const ed = monaco.editor.create(container, {
      value: '// 在此编写代码，光标停留处会向后端请求补全\n',
      language: 'python',
      theme: 'vs-dark',
      automaticLayout: true,
    });
    setEditor(ed);
    // 当光标停止 500ms 后发送请求
    let timer = null;
    ed.onDidChangeCursorSelection(() => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => invokeCompletion(ed), 600);
    });
    return () => {
      ed.dispose();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const invokeCompletion = async (ed) => {
    const model = ed.getModel();
    const position = ed.getPosition();
    const code = model.getValue();
    // Simple heuristic: send last line as user message
    const lines = code.split('\n');
    const lastLine = lines[lines.length - 1];
    try {
      const resp = await axios.post(`${apiUrl}/v1/completions`, {
        model: 'nvidia/llama-3.1-nemotron-70b-instruct',
        messages: [{ role: 'user', content: lastLine }],
        max_tokens: 100,
        temperature: 0.7,
      });
      const suggestion = resp.data.choices?.[0]?.message?.content || '';
      setOutput(suggestion);
      // Insert suggestion after current line
      const range = new monaco.Range(position.lineNumber, position.column, position.lineNumber, position.column);
      ed.executeEdits('completion', [{ range, text: suggestion }]);
    } catch (e) {
      console.error('Completion error', e);
      setOutput('Error fetching completion');
    }
  };

  return (
    <div className="App">
      <h1>Nimbus Code – AI 助力编辑器</h1>
      <div id="editor" style={{ height: '400px', border: '1px solid #555' }} />
      <div className="output">
        <h2>AI 建议</h2>
        <pre>{output}</pre>
      </div>
    </div>
  );
}

export default App;
