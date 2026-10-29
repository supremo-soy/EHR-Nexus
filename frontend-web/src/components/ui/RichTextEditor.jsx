import { useCallback, useEffect, useRef, useState } from 'react';
import { useEditor, EditorContent } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Placeholder from '@tiptap/extension-placeholder';
import { Bold, Italic, List, ListOrdered, Mic, MicOff, Wand2 } from 'lucide-react';

export default function RichTextEditor({ content, onChange, placeholder, onSuggest, label }) {
  const recognitionRef = useRef(null);
  const [isListening, setIsListening] = useState(false);
  // React can acknowledge an earlier edit after the editor has received more
  // keystrokes. Such acknowledgements must not replace newer editor content.
  const emitted = useRef([]);

  const editor = useEditor({
    extensions: [
      StarterKit,
      Placeholder.configure({
        placeholder: placeholder || 'Start typing...',
        emptyEditorClass: 'is-editor-empty',
      }),
    ],
    content: content || '',
    onUpdate: ({ editor }) => {
      const html = editor.getHTML();
      emitted.current.push(html);
      onChange(html);
    },
    editorProps: {
      attributes: {
        role: 'textbox', 'aria-multiline': 'true', 'aria-label': label || placeholder || 'Clinical note',
        class: 'prose dark:prose-invert max-w-none focus:outline-hidden min-h-[300px] p-4 text-sm text-slate-700 dark:text-slate-300',
      },
    },
  });

  useEffect(() => {
    if (!editor) return;
    const html = content || '';
    const acknowledgement = emitted.current.indexOf(html);
    if (acknowledgement !== -1) {
      emitted.current.splice(0, acknowledgement + 1);
      return;
    }
    if (editor.getHTML() !== html) {
      emitted.current = [];
      editor.commands.setContent(html, { emitUpdate: false });
    }
  }, [editor, content]);
  useEffect(() => () => recognitionRef.current?.stop(), []);

  const toggleListen = useCallback(() => {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
      alert("Voice dictation is not supported in this browser.");
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (isListening) { recognitionRef.current?.stop(); setIsListening(false); return; }
    const recognition = new SpeechRecognition();
    recognitionRef.current = recognition;
    recognition.continuous = false;
    recognition.interimResults = false;

    setIsListening(true);
    recognition.start();

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      if (editor) {
        editor.commands.insertContent(transcript + ' ');
      }
      setIsListening(false);
    };

    recognition.onerror = () => {
      setIsListening(false);
    };

    recognition.onend = () => {
      setIsListening(false);
    };
  }, [editor, isListening]);

  if (!editor) return null;

  return (
    <div className="flex-1 w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden focus-within:ring-2 focus-within:ring-primary/20 focus-within:border-primary/50 transition-all flex flex-col">
      <div className="bg-white dark:bg-slate-700 border-b border-slate-200 dark:border-slate-600 p-2 flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-1">
          <button type="button"
            onClick={() => editor.chain().focus().toggleBold().run()}
            className={`p-1.5 rounded-sm hover:bg-slate-100 dark:hover:bg-slate-600 transition-colors ${editor.isActive('bold') ? 'bg-slate-200 dark:bg-slate-600 text-primary' : 'text-slate-600 dark:text-slate-300'}`}
            aria-label="Bold" title="Bold"
          >
            <Bold size={16} />
          </button>
          <button type="button"
            onClick={() => editor.chain().focus().toggleItalic().run()}
            className={`p-1.5 rounded-sm hover:bg-slate-100 dark:hover:bg-slate-600 transition-colors ${editor.isActive('italic') ? 'bg-slate-200 dark:bg-slate-600 text-primary' : 'text-slate-600 dark:text-slate-300'}`}
            aria-label="Italic" title="Italic"
          >
            <Italic size={16} />
          </button>
          <div className="w-px h-4 bg-slate-300 dark:bg-slate-500 mx-1"></div>
          <button type="button"
            onClick={() => editor.chain().focus().toggleBulletList().run()}
            className={`p-1.5 rounded-sm hover:bg-slate-100 dark:hover:bg-slate-600 transition-colors ${editor.isActive('bulletList') ? 'bg-slate-200 dark:bg-slate-600 text-primary' : 'text-slate-600 dark:text-slate-300'}`}
            aria-label="Bullet List" title="Bullet List"
          >
            <List size={16} />
          </button>
          <button type="button"
            onClick={() => editor.chain().focus().toggleOrderedList().run()}
            className={`p-1.5 rounded-sm hover:bg-slate-100 dark:hover:bg-slate-600 transition-colors ${editor.isActive('orderedList') ? 'bg-slate-200 dark:bg-slate-600 text-primary' : 'text-slate-600 dark:text-slate-300'}`}
            aria-label="Numbered List" title="Numbered List"
          >
            <ListOrdered size={16} />
          </button>
        </div>

        <div className="flex items-center gap-2">
          {onSuggest && (
            <button type="button"
              onClick={onSuggest}
              className="flex items-center gap-1 px-2 py-1 text-xs font-bold text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-900/30 rounded-sm hover:bg-indigo-100 dark:hover:bg-indigo-900/50 transition-colors"
            >
              <Wand2 size={14} /> AI Suggest
            </button>
          )}
          <button type="button"
            onClick={toggleListen}
            className={`flex items-center gap-1 px-2 py-1 text-xs font-bold rounded-sm transition-colors ${
              isListening ? 'text-danger bg-danger/10 animate-pulse' : 'text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-600'
            }`}
            aria-label="Voice Dictation" title="Voice Dictation"
          >
            {isListening ? <MicOff size={14} /> : <Mic size={14} />}
            {isListening ? 'Listening...' : 'Dictate'}
          </button>
        </div>
      </div>
      <EditorContent editor={editor} className="flex-1 bg-slate-50 dark:bg-slate-800" />
      <style dangerouslySetInnerHTML={{__html: `
        .ProseMirror p.is-editor-empty:first-child::before {
          content: attr(data-placeholder);
          float: left;
          color: #94a3b8;
          pointer-events: none;
          height: 0;
        }
        .dark .ProseMirror p.is-editor-empty:first-child::before {
          color: #64748b;
        }
      `}} />
    </div>
  );
}
