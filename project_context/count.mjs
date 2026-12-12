// Approximate ordinary source tokens on the Mac using the pinned GGUF vocabulary.
// No special token parsing, normalization of chat messages, or network access.
import {readFileSync} from 'node:fs';
import {homedir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';

const meta = JSON.parse(readFileSync(join(homedir(),'.local','share','qwen4','vocab.json'),'utf8'));
const base = JSON.parse(readFileSync(new URL('../portability/baseline.json', import.meta.url),'utf8'));
const hash = createHash('sha256');
const len = Buffer.alloc(8);
for (const s of meta.tokens) {
    len.writeBigUInt64LE(BigInt(Buffer.byteLength(s)));
    hash.update(len).update(s);
}
if (meta.pre !== 'qwen4' || hash.digest('hex') !== base.target.token_order_sha256)
    throw Error('Refresh or requalify this model vocabulary');
const vocab = new Set(meta.tokens);
const ranks = new Map(meta.merges.map((s,i)=>[s,i]));
let spare = 256;
const bytes = Array.from({length:256},(_,n)=>String.fromCodePoint(
    (n>=33 && n<=126) || (n>=161 && n<=172) || n>=174 ? n : spare++));
const parts = /'(?:s|t|re|ve|m|ll|d)|[^\r\n\p{L}\p{N}]?[\p{L}\p{M}]+|\p{N}| ?[^\s\p{L}\p{M}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+/giu;
const memo = new Map();
function piece(word) {
    if(memo.has(word)) return memo.get(word);
    const symbols=Array.from(Buffer.from(word),n=>bytes[n]);
    let cost=1;
    if(!vocab.has(symbols.join(''))) {
        // Conservatively count long unbroken runs as bytes to bound quadratic work.
        while(symbols.length<=1024) {
            let best=Infinity, at=-1;
            for(let i=0;i+1<symbols.length;i++) {
                const rank=ranks.get(symbols[i]+' '+symbols[i+1]);
                if(rank<best) {best=rank; at=i;}
            }
            if(at===-1) break;
            symbols.splice(at,2,symbols[at]+symbols[at+1]);
        }
        cost=symbols.length;
    }
    if(memo.size<65536) memo.set(word,cost);
    return cost;
}
export function count(text) {
    let n=0;
    for (const match of text.matchAll(parts)) n+=piece(match[0]);
    return n;
}
if(process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
    const n=count(readFileSync(process.argv[2] ?? 0,'utf8'));
    console.log(JSON.stringify({source_tokens:n,within_28Ki:n<=28672,remaining_at_32K:32768-n}));
}
