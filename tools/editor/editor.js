import {basicSetup} from "codemirror";
import {EditorView, lineNumbers, gutter, GutterMarker, keymap} from "@codemirror/view";
import {EditorState, Compartment, StateEffect} from "@codemirror/state";
import {StreamLanguage, indentUnit} from "@codemirror/language";
import {indentWithTab} from "@codemirror/commands";

const keywords = new Set("import as export let fun if else for in while return break continue true false null and or not".split(" "));
const zzj = StreamLanguage.define({
    startState: () => ({comment: 0, string: false, depth: 0}),
    token(stream, state) {
        if (!state.string && !state.comment) {
            if (stream.eatSpace()) return null;
            if (stream.match("//")) { stream.skipToEnd(); return "comment"; }
            if (stream.match("/*")) state.comment++;
            else if (stream.eat('"')) state.string = true;
            else if (stream.match(/^\d+/)) return "number";
            else if (stream.match(/^[\p{L}_][\p{L}\p{N}_]*/u))
                return keywords.has(stream.current()) ? "keyword" : "variableName";
            else {
                const c = stream.next();
                if (c === "{") state.depth++;
                if (c === "}") state.depth = Math.max(0, state.depth - 1);
                return null;
            }
        }
        if (state.comment) {
            while (!stream.eol()) {
                if (stream.match("/*")) state.comment++;
                else if (stream.match("*/")) { if (!--state.comment) break; }
                else stream.next();
            }
            return "comment";
        }
        while (!stream.eol()) {
            const c = stream.next();
            if (c === "\\") stream.next();
            else if (c === '"') { state.string = false; break; }
        }
        return "string";
    },
    indent: (state, after, cx) => Math.max(0, state.depth - Number(/^\s*}/.test(after))) * cx.unit
});

const lock = new Compartment();
const repaint = StateEffect.define();
class Breakpoint extends GutterMarker {
    toDOM() { return document.createTextNode("●"); }
}
const dot = new Breakpoint();
export function mount(parent, hooks) {
    const extensions = [
        gutter({
            class: "breakpoints",
            initialSpacer: () => dot,
            lineMarker: (view, line) => hooks.marked(view.state.doc.lineAt(line.from).number) ? dot : null,
            lineMarkerChange: u => u.transactions.some(t => t.effects.some(e => e.is(repaint))),
            domEventHandlers: {mousedown(view, line) {
                hooks.toggle(view.state.doc.lineAt(line.from).number);
                return true;
            }}
        }),
        lineNumbers({domEventHandlers:{mousedown(view, line) {
            hooks.toggle(view.state.doc.lineAt(line.from).number);
            return true;
        }}}),
        basicSetup, zzj, indentUnit.of("    "), keymap.of([indentWithTab]),
        lock.of(EditorState.readOnly.of(false)),
        EditorView.contentAttributes.of({"aria-label": "ZZJ 源码"}),
        EditorView.updateListener.of(u => { if (u.docChanged) hooks.changed(); })
    ];
    const make = doc => EditorState.create({doc, extensions});
    const view = new EditorView({parent, state: make("")});
    return {
        get state() { return view.state; },
        get text() { return view.state.doc.toString(); },
        open(state) { view.setState(typeof state === "string" ? make(state) : state); },
        refresh() { view.dispatch({effects: repaint.of(null)}); },
        readOnly(value) {
            if (view.state.readOnly !== value)
                view.dispatch({effects: lock.reconfigure(EditorState.readOnly.of(value))});
        },
        jump(line, column=1) {
            const row = view.state.doc.line(Math.max(1, Math.min(view.state.doc.lines, line)));
            const offset = Array.from(row.text).slice(0, column-1).join("").length;
            const pos = row.from + offset;
            view.dispatch({selection:{anchor:pos}, effects:EditorView.scrollIntoView(pos,{y:"center"})});
        },
        focus() { view.focus(); }
    };
}
