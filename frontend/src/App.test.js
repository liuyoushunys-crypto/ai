// Jest + React Testing Library test for App component
import React from 'react';
import { render, screen, act, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import App from './App';
import axios from 'axios';

jest.mock('axios');

// Mock monaco-editor module used by App
jest.mock('monaco-editor', () => {
  const mockRange = jest.fn().mockImplementation((sLine, sCol, eLine, eCol) => ({
    startLineNumber: sLine,
    startColumn: sCol,
    endLineNumber: eLine,
    endColumn: eCol,
  }));

  let cursorCallback = null;
  const mockEditor = {
    onDidChangeCursorSelection: jest.fn((cb) => {
      cursorCallback = cb;
    }),
    getModel: jest.fn(() => ({
      getValue: jest.fn(() => 'print(\"hello\")\n'),
    })),
    getPosition: jest.fn(() => ({ lineNumber: 2, column: 1 })),
    executeEdits: jest.fn(),
    dispose: jest.fn(),
    // expose a helper to trigger the stored cursor‑change callback
    __triggerCursorChange: () => {
      if (cursorCallback) cursorCallback();
    },
  };

  const mockCreate = jest.fn(() => mockEditor);
  return {
    editor: {
      create: mockCreate,
    },
    Range: mockRange,
  };
});

describe('App component', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    jest.clearAllMocks();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  test('renders heading and editor container', () => {
    render(<App />);
    expect(screen.getByText('Nimbus Code – AI 助力编辑器')).toBeInTheDocument();
    // The editor container is a div with role="textbox" only when accessibility is turned on;
    // we just check its existence by id.
    expect(document.getElementById('editor')).toBeInTheDocument();
  });

  test('idle cursor triggers POST and shows AI suggestion', async () => {
    const suggestion = 'print("world")\n';
    (axios.post as jest.Mock).mockResolvedValue({
      data: { choices: [{ message: { content: suggestion } }] },
    });

    render(<App />);
    const monaco = require('monaco-editor');
    const editorInstance = monaco.editor.create.mock.results[0].value;

    // Simulate a cursor selection change – this starts the debounce timer.
    act(() => {
      editorInstance.__triggerCursorChange();
    });

    // Fast‑forward the 600 ms debounce.
    act(() => {
      jest.advanceTimersByTime(600);
    });

    // Wait for async UI update after the mocked axios call.
    await waitFor(() => {
      expect(axios.post).toHaveBeenCalledTimes(1);
      // The suggestion appears inside the <pre> element.
      expect(screen.getByText(suggestion.trim())).toBeInTheDocument();
    });
  });
});
