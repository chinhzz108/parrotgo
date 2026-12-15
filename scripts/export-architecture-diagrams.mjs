import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const tools = path.join(root, '.tmp', 'diagram-tools', 'node_modules');
const { renderMermaid } = await import(pathToFileURL(path.join(tools, '@mermaid-js', 'mermaid-cli', 'src', 'index.js')));
const require = createRequire(path.join(tools, 'package.json'));
const puppeteer = require('puppeteer');
const source = await fs.readFile(path.join(root, 'architecture_diagram.md'), 'utf8');
const diagrams = [...source.matchAll(/```mermaid\r?\n([\s\S]*?)```/g)];
if (diagrams.length !== 7) throw new Error(`Expected 7 diagrams, found ${diagrams.length}`);
const out = path.join(root, 'outputs', 'architecture-diagrams');
await fs.mkdir(out, { recursive: true });
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  userDataDir: path.join(root, '.tmp', 'diagram-chrome'),
});
try {
  for (const [i, match] of diagrams.entries()) {
    const name = `diagram-${String(i + 1).padStart(2, '0')}`;
    await fs.writeFile(path.join(out, `${name}.mmd`), match[1], 'utf8');
    for (const format of ['svg', 'png', 'pdf']) {
      const result = await renderMermaid(browser, match[1], format, {
        viewport: { width: 2400, height: 1600, deviceScaleFactor: 2 },
        backgroundColor: 'white', pdfFit: true,
        mermaidConfig: {
          theme: 'default', fontFamily: 'Arial, sans-serif',
          flowchart: { htmlLabels: true, useMaxWidth: false },
          sequence: { useMaxWidth: false, wrap: true },
        },
      });
      await fs.writeFile(path.join(out, `${name}.${format}`), result.data);
    }
    console.log(`Exported ${name}: SVG, PNG, PDF`);
  }
} finally {
  await browser.close();
}
