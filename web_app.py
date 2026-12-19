"""Loopback-only browser interface for headless environments.

Run with ``python web_app.py`` and open http://127.0.0.1:8765.
The desktop Tkinter interface remains available via ``python main.py``.
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from typing import Any
from urllib.parse import parse_qs, urlparse

import psycopg

from dataclasses import asdict
from analysis.benchmark import benchmark_node_counts
from analysis.metrics import calculate_domain_cost, savings_report
from core.generator import generate_random_graph
from core.graph import Graph, Node
from core.kruskal import Kruskal
from core.prim import Prim
from data.postgres_storage import DEFAULT_DATABASE_URL, PostgresStore
from data.storage import graph_from_csv, graph_from_dict, graph_to_csv, graph_to_dict, load_json

HOST = "127.0.0.1"
PORT = 8765

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Network Cable / Road Planner</title>
<style>
/* From Uiverse.io by Novaxlo - https://uiverse.io/Novaxlo/rotten-lionfish-4
   MIT License, Copyright (c) Novaxlo (Novaxlo) */
/* From Uiverse.io by Pankaj-Meharchandani - https://uiverse.io/Pankaj-Meharchandani/tiny-puma-82
   MIT License, Copyright (c) Lakshay-art (Lakshay Gupta), Pankaj-Meharchandani (Pankaj Meharchandani) */
/* From Uiverse.io by ommanav_2060 - https://uiverse.io/ommanav_2060/pretty-cougar-78
   MIT License, Copyright (c) ommanav_2060 (Om Manav) */
/* From Uiverse.io by Yaya12085 - https://uiverse.io/Yaya12085/stupid-starfish-12
   MIT License, Copyright (c) Yaya12085 (Yaya Mohamed) */
*{box-sizing:border-box}
body{font:15px system-ui,sans-serif;margin:0;background:transparent;color:#eeeaf7}
.planner-radar-pattern{position:fixed;inset:0;background-color:#09090b;background-image:linear-gradient(rgba(139,92,246,.1) .1em,transparent .1em),linear-gradient(90deg,rgba(139,92,246,.1) .1em,transparent .1em);background-size:3em 3em;overflow:hidden;z-index:0}
.planner-radar-pattern::before{content:"";position:absolute;top:50%;left:50%;width:150vw;height:150vh;transform:translate(-50%,-50%);background:repeating-radial-gradient(circle,transparent 0,transparent 2.9em,rgba(139,92,246,.2) 3em);z-index:1}
.planner-radar-pattern::after{content:"";position:absolute;top:50%;left:50%;width:40em;height:40em;margin-top:-20em;margin-left:-20em;border-radius:50%;background:conic-gradient(from 0deg,transparent 75%,rgba(139,92,246,.5) 100%);animation:planner-radar-spin 4s linear infinite;z-index:2}
.planner-radar-center{position:absolute;top:50%;left:50%;width:1em;height:1em;transform:translate(-50%,-50%);background:#a78bfa;border-radius:50%;z-index:3;animation:planner-pulse-dot 2s ease-in-out infinite}
@keyframes planner-radar-spin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
@keyframes planner-pulse-dot{0%,100%{box-shadow:0 0 .8em .2em rgba(139,92,246,.6)}50%{box-shadow:0 0 2em .5em rgba(139,92,246,1)}}
header{position:relative;z-index:1;background:rgba(13,13,22,.86);color:white;padding:16px 24px;border-bottom:1px solid rgba(167,139,250,.35);backdrop-filter:blur(8px)}
main{position:relative;z-index:1;max-width:1250px;margin:18px auto;padding:0 16px;display:grid;grid-template-columns:1.5fr 1fr;gap:16px}
section{background:rgba(19,19,29,.92);border:1px solid rgba(167,139,250,.3);border-radius:8px;padding:14px;box-shadow:0 12px 30px #0005}
h1{font-size:21px;margin:0}h2{font-size:17px;margin:0 0 12px;color:#d9ccff}
#graph{width:100%;height:520px;background:#101018;border:1px solid #514176;border-radius:5px}
label{display:inline-block;margin:4px 8px 4px 0}
.planner-value-input,select{padding:8px 10px;border:1px solid #8e6eac;border-radius:7px;background:#f2e2c4;color:#3a2e20;max-width:100%}
.planner-value-input:focus,select:focus{outline:2px solid #a78bfa;outline-offset:1px}
button{background:#6544a6;color:white;border:0;border-radius:5px;padding:8px 11px;cursor:pointer;margin:3px}
button:hover{background:#7956bd}button:disabled{opacity:.6;cursor:wait}
fieldset{border:0;padding:0;margin:6px 0}table{border-collapse:collapse;width:100%;margin-top:8px}
th,td{text-align:left;padding:6px;border-bottom:1px solid #383047}
pre{white-space:pre-wrap;max-height:230px;overflow:auto;background:#111119;padding:8px;border-radius:5px;color:#ded6ec}
.muted{color:#b5aac6}.error{color:#ff9797}.node{fill:#6344a4;stroke:#e8ddff;stroke-width:2}.chosen{stroke:#f3a712;stroke-width:5}
.planner-search-grid{height:100%;width:100%;background-image:linear-gradient(to right,#4d4030 1px,transparent 1px),linear-gradient(to bottom,#4d4030 1px,transparent 1px);background-size:1rem 1rem;background-position:center;position:absolute;inset:0;z-index:-1;filter:blur(1px)}
.planner-search-shell{position:relative;display:flex;align-items:center;justify-content:center;max-width:354px;height:76px;margin:10px auto 16px}
.planner-search-layer{height:70px;width:min(100%,314px);position:absolute;overflow:hidden;z-index:-1;border-radius:12px;filter:blur(3px)}
.planner-search-white{height:63px;width:min(100%,307px);border-radius:10px;filter:blur(2px)}
.planner-search-border{height:59px;width:min(100%,303px);border-radius:11px;filter:blur(.5px)}
.planner-search-dark{height:65px;width:min(100%,312px)}
.planner-search-layer::before{content:"";position:absolute;top:50%;left:50%;width:600px;height:600px;transform:translate(-50%,-50%) rotate(82deg);background-repeat:no-repeat;background-image:conic-gradient(transparent,#725d4a,transparent 10%,transparent 50%,#d16e5a,transparent 60%);transition:all 2s}
.planner-search-white::before{transform:translate(-50%,-50%) rotate(83deg);filter:brightness(1.4);background-image:conic-gradient(transparent,#dcb483,transparent 8%,transparent 50%,#d16e5a,transparent 58%)}
.planner-search-border::before{transform:translate(-50%,-50%) rotate(70deg);filter:brightness(1.3);background-image:conic-gradient(#3a2e20,#c98f65 5%,#3a2e20 14%,#3a2e20 50%,#f28e8e 60%,#3a2e20 64%)}
.planner-search-glow{height:130px;width:min(100%,354px);filter:blur(30px);opacity:.4}
.planner-search-glow::before{width:999px;height:999px;transform:translate(-50%,-50%) rotate(60deg);background-image:conic-gradient(#000,#c98f65 5%,#000 38%,#000 50%,#f28e8e 60%,#000 87%)}
.planner-search-shell:focus-within .planner-search-dark::before,.planner-search-shell:hover .planner-search-dark::before{transform:translate(-50%,-50%) rotate(262deg);transition:all 4s}
.planner-search-shell:focus-within .planner-search-glow::before,.planner-search-shell:hover .planner-search-glow::before{transform:translate(-50%,-50%) rotate(240deg);transition:all 4s}
.planner-search-shell:focus-within .planner-search-white::before,.planner-search-shell:hover .planner-search-white::before{transform:translate(-50%,-50%) rotate(263deg);transition:all 4s}
.planner-search-shell:focus-within .planner-search-border::before,.planner-search-shell:hover .planner-search-border::before{transform:translate(-50%,-50%) rotate(250deg);transition:all 4s}
.planner-search-main{position:relative;width:min(100%,314px);font-family:"Courier New",monospace}
.planner-search-input{background:#f2e2c4;color:#3a2e20;border:0;width:100%;height:56px;border-radius:10px;padding:0 59px;font-size:18px}
.planner-search-input::placeholder{color:#857754}.planner-search-input:focus{outline:none}
.planner-search-pink{pointer-events:none;position:absolute;width:30px;height:20px;top:10px;left:5px;background:#f28e8e;filter:blur(20px);opacity:.8;transition:all 2s}
.planner-search-main:hover .planner-search-pink{opacity:0}
.planner-search-icon{position:absolute;left:20px;top:15px;color:#c98f65;pointer-events:none}
.planner-search-filter{position:absolute;top:8px;right:8px;width:38px;height:40px;display:grid;place-items:center;overflow:hidden;border-radius:10px;background:linear-gradient(180deg,#a57d52,#846846,#6b5342);z-index:2}
.planner-search-filter-border{position:absolute;top:7px;right:7px;width:40px;height:42px;overflow:hidden;border-radius:10px}
.planner-search-filter-border::before{content:"";position:absolute;top:50%;left:50%;width:600px;height:600px;transform:translate(-50%,-50%) rotate(90deg);background-image:conic-gradient(transparent,#a57d52,transparent 50%,transparent 50%,#a57d52,transparent);animation:planner-search-rotate 4s linear infinite}
@keyframes planner-search-rotate{to{transform:translate(-50%,-50%) rotate(450deg)}}
.planner-search-filter svg{width:27px;height:27px}
.planner-loader-overlay{position:fixed;inset:0;z-index:1000;display:flex;align-items:center;justify-content:center;background:rgba(4,4,10,.78);backdrop-filter:blur(4px)}
[hidden]{display:none!important}
.planner-earth{display:flex;flex-direction:column;align-items:center}
.planner-earth-loader{--watercolor:#3344c1;--landcolor:#7cc133;width:7.5em;height:7.5em;background-color:var(--watercolor);position:relative;overflow:hidden;border-radius:50%;box-shadow:inset 0 .5em rgb(255 255 255 / 25%),inset 0 -.5em rgb(0 0 0 / 25%);border:solid .15em white;animation:planner-earth-startround 1s;animation-iteration-count:1}
.planner-earth p{color:white;display:flex;justify-content:center;align-items:center;padding-top:.25em;font-size:1.25em;font-family:"Gill Sans","Gill Sans MT",Calibri,"Trebuchet MS",sans-serif}
.planner-earth-loader svg:nth-child(1){position:absolute;bottom:-2em;width:7em;height:auto;animation:planner-earth-round1 5s infinite linear .75s}
.planner-earth-loader svg:nth-child(2){position:absolute;top:-3em;width:7em;height:auto;animation:planner-earth-round1 5s infinite linear}
.planner-earth-loader svg:nth-child(3){position:absolute;top:-2.5em;width:7em;height:auto;animation:planner-earth-round2 5s infinite linear}
.planner-earth-loader svg:nth-child(4){position:absolute;bottom:-2.2em;width:7em;height:auto;animation:planner-earth-round2 5s infinite linear .75s}
@keyframes planner-earth-startround{0%,75%{filter:brightness(500%);box-shadow:none}100%{filter:brightness(100%);box-shadow:inset 0 .5em rgb(255 255 255 / 25%),inset 0 -.5em rgb(0 0 0 / 25%)}}
@keyframes planner-earth-round1{0%{left:-2em;opacity:1;transform:skewX(0) rotate(0)}30%{left:-6em;opacity:1;transform:skewX(-25deg) rotate(25deg)}31%{left:-6em;opacity:0;transform:skewX(-25deg) rotate(25deg)}35%{left:7em;opacity:0;transform:skewX(25deg) rotate(-25deg)}45%{left:7em;opacity:1;transform:skewX(25deg) rotate(-25deg)}100%{left:-2em;opacity:1;transform:skewX(0) rotate(0)}}
@keyframes planner-earth-round2{0%{left:5em;opacity:1;transform:skewX(0) rotate(0)}75%{left:-7em;opacity:1;transform:skewX(-25deg) rotate(25deg)}76%{left:-7em;opacity:0;transform:skewX(-25deg) rotate(25deg)}77%{left:8em;opacity:0;transform:skewX(25deg) rotate(-25deg)}80%{left:8em;opacity:1;transform:skewX(25deg) rotate(-25deg)}100%{left:5em;opacity:1;transform:skewX(0) rotate(0)}}
.planner-demo-login{margin-top:18px;padding:14px;background:#fff;color:#111827;border-radius:.5rem;box-shadow:0 10px 15px -3px #0002,0 4px 6px -2px #0001}
.planner-demo-login-title{font-size:1.25rem;line-height:1.75rem;font-weight:600;text-align:center;color:#000}
.planner-login-input-container{position:relative}
.planner-login-input-container input,.planner-login-submit{outline:none;border:1px solid #e5e7eb;margin:8px 0}
.planner-login-input-container input{background:#fff;padding:1rem;padding-right:3rem;font-size:.875rem;line-height:1.25rem;width:100%;border-radius:.5rem;box-shadow:0 1px 2px #0000000d}
.planner-login-input-container span{display:grid;position:absolute;top:0;bottom:0;right:0;padding:0 1rem;place-content:center}
.planner-login-input-container span svg{color:#9ca3af;width:1rem;height:1rem}
.planner-login-submit{display:block;padding:.75rem 1.25rem;background:#4f46e5;color:white;font-size:.875rem;line-height:1.25rem;font-weight:500;width:100%;border-radius:.5rem;text-transform:uppercase}
.planner-login-note{color:#6b7280;font-size:.875rem;line-height:1.25rem;text-align:center}
@media(max-width:850px){main{grid-template-columns:1fr}#graph{height:400px}}
</style>
</head>
<body>
<div class="planner-radar-pattern" aria-hidden="true"><div class="planner-radar-center"></div></div>
<div id="planner-loader" class="planner-loader-overlay" role="status" aria-live="polite" hidden>
  <div class="planner-earth">
    <div class="planner-earth-loader">
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><path transform="translate(100 100)" d="M29.4,-17.4C33.1,1.8,27.6,16.1,11.5,31.6C-4.7,47,-31.5,63.6,-43,56C-54.5,48.4,-50.7,16.6,-41,-10.9C-31.3,-38.4,-15.6,-61.5,-1.4,-61C12.8,-60.5,25.7,-36.5,29.4,-17.4Z" fill="#7CC133"></path></svg>
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><path transform="translate(100 100)" d="M31.7,-55.8C40.3,-50,45.9,-39.9,49.7,-29.8C53.5,-19.8,55.5,-9.9,53.1,-1.4C50.6,7.1,43.6,14.1,41.8,27.6C40.1,41.1,43.4,61.1,37.3,67C31.2,72.9,15.6,64.8,1.5,62.2C-12.5,59.5,-25,62.3,-31.8,56.7C-38.5,51.1,-39.4,37.2,-49.3,26.3C-59.1,15.5,-78,7.7,-77.6,0.2C-77.2,-7.2,-57.4,-14.5,-49.3,-28.4C-41.2,-42.4,-44.7,-63,-38.5,-70.1C-32.2,-77.2,-16.1,-70.8,-2.3,-66.9C11.6,-63,23.1,-61.5,31.7,-55.8Z" fill="#7CC133"></path></svg>
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><path transform="translate(100 100)" d="M30.6,-49.2C42.5,-46.1,57.1,-43.7,67.6,-35.7C78.1,-27.6,84.6,-13.8,80.3,-2.4C76.1,8.9,61.2,17.8,52.5,29.1C43.8,40.3,41.4,53.9,33.7,64C26,74.1,13,80.6,2.2,76.9C-8.6,73.1,-17.3,59,-30.6,52.1C-43.9,45.3,-61.9,45.7,-74.1,38.2C-86.4,30.7,-92.9,15.4,-88.6,2.5C-84.4,-10.5,-69.4,-20.9,-60.7,-34.6C-52.1,-48.3,-49.8,-65.3,-40.7,-70C-31.6,-74.8,-15.8,-67.4,-3.2,-61.8C9.3,-56.1,18.6,-52.3,30.6,-49.2Z" fill="#7CC133"></path></svg>
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><path transform="translate(100 100)" d="M39.4,-66C48.6,-62.9,51.9,-47.4,52.9,-34.3C53.8,-21.3,52.4,-10.6,54.4,1.1C56.3,12.9,61.7,25.8,57.5,33.2C53.2,40.5,39.3,42.3,28.2,46C17,49.6,8.5,55.1,1.3,52.8C-5.9,50.5,-11.7,40.5,-23.6,37.2C-35.4,34,-53.3,37.5,-62,32.4C-70.7,27.4,-70.4,13.7,-72.4,-1.1C-74.3,-15.9,-78.6,-31.9,-73.3,-43C-68.1,-54.2,-53.3,-60.5,-39.5,-60.9C-25.7,-61.4,-12.9,-56,1.1,-58C15.1,-59.9,30.2,-69.2,39.4,-66Z" fill="#7CC133"></path></svg>
    </div>
    <p>Connecting...</p>
  </div>
</div>
<header><h1>Network Cable / Road Planner</h1><span>Prim and Kruskal · local browser interface · <span id="databaseStatus">Connecting to PostgreSQL…</span></span></header>
<main>
<section>
  <h2>Network graph</h2>
  <svg id="graph" viewBox="0 0 800 520" role="img" aria-label="Network graph"></svg>
  <fieldset>
    <label>Node <input class="planner-value-input" id="nodeName" maxlength="40" placeholder="Location"></label>
    <label>X <input class="planner-value-input" id="nodeX" type="number" value="100"></label>
    <label>Y <input class="planner-value-input" id="nodeY" type="number" value="100"></label>
    <button onclick="addNode()">Add node</button>
    <button onclick="removeNode()">Delete node</button>
  </fieldset>
  <fieldset>
    <label>From <select id="from"></select></label>
    <label>To <select id="to"></select></label>
    <label>Weight <input class="planner-value-input" id="weight" type="number" min="0.000001" step="any" value="1"></label>
    <label>Penalty × <input class="planner-value-input" id="penalty" type="number" min="1" step="any" value="1"></label>
    <label><input id="edgeBlocked" type="checkbox"> Forbidden</label>
    <button onclick="addEdge()">Add edge</button>
    <button onclick="removeEdge()">Delete edge</button>
  </fieldset>
  <fieldset>
    <label>Prim start <select id="start"></select></label>
    <label>Domain <select id="domain"><option value="cable">Cable Planning (m)</option><option value="road">Road Planning (km)</option></select></label>
    <label>Rate Rs/unit <input class="planner-value-input" id="costPerUnit" type="number" min="0" step="any" value="100"></label>
    <label>Fixed Rs <input class="planner-value-input" id="fixedCost" type="number" min="0" step="any" value="500"></label>
    <button onclick="run('kruskal')">Run Kruskal</button>
    <button onclick="run('prim')">Run Prim</button>
    <button onclick="compare()">Compare both</button>
    <button onclick="loadSample()">Load CLRS sample</button>
  </fieldset>
  <fieldset>
    <label>Random nodes <input class="planner-value-input" id="randomCount" type="number" min="1" max="500" value="12"></label>
    <label>Density <input class="planner-value-input" id="randomDensity" type="number" min="0" max="1" step="0.05" value="0.3"></label>
    <label><input id="ensureConnected" type="checkbox" checked> Ensure connected</label>
    <button onclick="randomGraph()">Generate random graph</button>
  </fieldset>
  <fieldset>
    <input id="graphFile" type="file" accept=".json,.csv,application/json,text/csv">
    <button onclick="importGraph()">Import selected file</button>
    <button onclick="exportGraph('json')">Export JSON</button>
    <button onclick="exportGraph('csv')">Export CSV</button>
    <button onclick="loadHistory()">Refresh history</button>
    <button onclick="runBenchmark()">Benchmark</button>
  </fieldset>
  <p id="status" class="muted">Ready.</p>
</section>
<section>
  <h2>Minimum network</h2>
  <div class="planner-search-shell">
    <div class="planner-search-grid" aria-hidden="true"></div>
    <div class="planner-search-layer planner-search-glow"></div>
    <div class="planner-search-layer planner-search-dark"></div>
    <div class="planner-search-layer planner-search-dark"></div>
    <div class="planner-search-layer planner-search-dark"></div>
    <div class="planner-search-layer planner-search-white"></div>
    <div class="planner-search-layer planner-search-border"></div>
    <div id="planner-search-main" class="planner-search-main">
      <input class="planner-search-input" id="graphSearch" type="search" placeholder="Search nodes or edges..." aria-label="Search nodes or edges">
      <div class="planner-search-pink"></div>
      <div class="planner-search-filter-border"></div>
      <div class="planner-search-filter" aria-hidden="true"><svg fill="none" viewBox="4.8 4.56 14.832 15.408" preserveAspectRatio="none"><path stroke-linejoin="round" stroke-linecap="round" stroke-miterlimit="10" stroke-width="1" stroke="#d6d6e6" d="M8.16 6.65002H15.83C16.47 6.65002 16.99 7.17002 16.99 7.81002V9.09002C16.99 9.56002 16.7 10.14 16.41 10.43L13.91 12.64C13.56 12.93 13.33 13.51 13.33 13.98V16.48C13.33 16.83 13.1 17.29 12.81 17.47L12 17.98C11.24 18.45 10.2 17.92 10.2 16.99V13.91C10.2 13.5 9.97 12.98 9.73 12.69L7.52 10.36C7.23 10.08 7 9.55002 7 9.20002V7.87002C7 7.17002 7.52 6.65002 8.16 6.65002Z"></path></svg></div>
      <div class="planner-search-icon" aria-hidden="true"><svg width="24" height="24" fill="none" stroke="#c98f65" stroke-width="2" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.35-4.35"></path></svg></div>
    </div>
  </div>
  <p id="summary">Add locations and connections, then run an algorithm.</p>
  <table><thead><tr><th>Selected connection</th><th>Cost</th></tr></thead><tbody id="result"></tbody></table>
  <h2 style="margin-top:18px">Algorithm step log</h2><pre id="steps"></pre>
  <h2 style="margin-top:18px">Recent database runs</h2>
  <table><thead><tr><th>Time / algorithm</th><th>Cost</th><th>Nodes / edges</th></tr></thead><tbody id="history"></tbody></table>
  <h2 style="margin-top:18px">Benchmark results</h2><pre id="benchmarkResults">No benchmark run yet.</pre>
  <form class="planner-demo-login" id="demoLogin">
    <p class="planner-demo-login-title">Demo sign in</p>
    <div class="planner-login-input-container">
      <input placeholder="Enter email" type="email" aria-label="Demo email">
      <span aria-hidden="true"><svg stroke="currentColor" viewBox="0 0 24 24" fill="none"><path d="M16 12a4 4 0 10-8 0 4 4 0 008 0zm0 0v1.5a2.5 2.5 0 005 0V12a9 9 0 10-9 9m4.5-1.206a8.959 8.959 0 01-4.5 1.207" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></path></svg></span>
    </div>
    <div class="planner-login-input-container">
      <input placeholder="Enter password" type="password" aria-label="Demo password">
      <span aria-hidden="true"><svg stroke="currentColor" viewBox="0 0 24 24" fill="none"><path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></path><path d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></path></svg></span>
    </div>
    <button class="planner-login-submit" type="submit">Sign in</button>
    <p class="planner-login-note">Demo only — not connected to authentication.</p>
  </form>
</section>
</main>
<script>
const svg=document.getElementById('graph');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const loader=document.getElementById('planner-loader');
const loaderTokens=new Set();
let activeClickToken=null;
let latestResult=null;
function updateLoader(){loader.hidden=loaderTokens.size===0}
document.addEventListener('click',event=>{
  if(!event.target.closest('button'))return;
  const token={inFlight:0,minElapsed:false,finished:false};
  loaderTokens.add(token);activeClickToken=token;updateLoader();
  setTimeout(()=>{if(token.inFlight===0)token.finished=true;releaseLoaderIfReady(token)},0);
  setTimeout(()=>{token.minElapsed=true;releaseLoaderIfReady(token)},3000);
},true);
function releaseLoaderIfReady(token){if(token.finished&&token.minElapsed){loaderTokens.delete(token);updateLoader()}}
async function api(url,body){
  const token=activeClickToken;activeClickToken=null;if(token)token.inFlight++;
  try{
    const response=await fetch(url,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
    const type=response.headers.get('content-type')||'';
    const data=type.includes('json')?await response.json():await response.text();
    if(!response.ok)throw Error(typeof data==='object'?(data.error||response.statusText):data||response.statusText);return data;
  }finally{if(token){token.inFlight--;token.finished=true;releaseLoaderIfReady(token)}}
}
function say(text,error=false){const el=document.getElementById('status');el.textContent=text;el.className=error?'error':'muted'}
function invalidateRun(){
  latestResult=null;
  document.getElementById('summary').textContent='Add locations and connections, then run an algorithm.';
  document.getElementById('result').innerHTML='';
  document.getElementById('steps').textContent='';
}
function runOptions(){return{domain:document.getElementById('domain').value,cost_per_unit:Number(document.getElementById('costPerUnit').value),fixed_cost:Number(document.getElementById('fixedCost').value)}}
function renderRunDetails(){
  if(!latestResult)return;
  const query=document.getElementById('graphSearch').value.trim().toLowerCase();
  const edgeMatches=e=>!query||`${e.source} ${e.target} ${e.weight}`.toLowerCase().includes(query);
  document.getElementById('result').innerHTML=latestResult.mst_edges.filter(edgeMatches).map(e=>`<tr><td>${esc(e.source)} — ${esc(e.target)}</td><td>${e.weight}</td></tr>`).join('');
  document.getElementById('steps').textContent=latestResult.steps.filter(s=>edgeMatches(s.edge)).map(s=>`${s.action.toUpperCase()}: ${s.edge.source} — ${s.edge.target} (${s.edge.weight}) — ${s.reason}`).join('\n');
}
async function refresh(){
  const g=await api('/api/graph');const names=g.nodes.map(n=>n.name);
  for(const id of ['from','to','start']){
    const sel=document.getElementById(id),old=sel.value;sel.innerHTML=names.map(n=>`<option>${esc(n)}</option>`).join('');
    if(names.includes(old))sel.value=old;
  }
  svg.innerHTML='';
  const query=document.getElementById('graphSearch').value.trim().toLowerCase();
  const selected=new Set((latestResult?.mst_edges||[]).map(e=>[e.source,e.target].sort().join('|')));
  const maxX=Math.max(1,...g.nodes.map(n=>n.x)),minX=Math.min(0,...g.nodes.map(n=>n.x));
  const maxY=Math.max(1,...g.nodes.map(n=>n.y)),minY=Math.min(0,...g.nodes.map(n=>n.y));
  const px=x=>35+(x-minX)/(maxX-minX||1)*730,py=y=>485-(y-minY)/(maxY-minY||1)*450;
  for(const e of g.edges){
    if(query&&!`${e.source} ${e.target} ${e.weight}`.toLowerCase().includes(query))continue;
    const a=g.nodes.find(n=>n.name===e.source),b=g.nodes.find(n=>n.name===e.target);
    if(!a||!b)continue;
    const line=document.createElementNS('http://www.w3.org/2000/svg','line');
    line.setAttribute('x1',px(a.x));line.setAttribute('y1',py(a.y));line.setAttribute('x2',px(b.x));line.setAttribute('y2',py(b.y));
    const chosen=selected.has([e.source,e.target].sort().join('|'));
    line.setAttribute('stroke',chosen?'#a78bfa':'#9aaab2');line.setAttribute('stroke-width',chosen?5:2);svg.appendChild(line);
    const label=document.createElementNS('http://www.w3.org/2000/svg','text');
    label.setAttribute('x',(px(a.x)+px(b.x))/2);label.setAttribute('y',(py(a.y)+py(b.y))/2-5);label.setAttribute('font-size','12');label.textContent=e.weight;svg.appendChild(label);
  }
  for(const n of g.nodes){
    if(query&&!n.name.toLowerCase().includes(query))continue;
    const circle=document.createElementNS('http://www.w3.org/2000/svg','circle');circle.setAttribute('cx',px(n.x));circle.setAttribute('cy',py(n.y));circle.setAttribute('r',18);circle.setAttribute('class','node');svg.appendChild(circle);
    const label=document.createElementNS('http://www.w3.org/2000/svg','text');label.setAttribute('x',px(n.x));label.setAttribute('y',py(n.y)+4);label.setAttribute('fill','white');label.setAttribute('text-anchor','middle');label.setAttribute('font-size','11');label.textContent=n.name;svg.appendChild(label);
  }
}
async function addNode(){try{await api('/api/node',{name:document.getElementById('nodeName').value,x:Number(document.getElementById('nodeX').value),y:Number(document.getElementById('nodeY').value)});invalidateRun();await refresh();say('Location added.')}catch(e){say(e.message,true)}}
async function removeNode(){try{await api('/api/remove-node',{name:document.getElementById('nodeName').value});invalidateRun();await refresh();say('Location deleted.')}catch(e){say(e.message,true)}}
async function addEdge(){try{await api('/api/edge',{source:document.getElementById('from').value,target:document.getElementById('to').value,weight:Number(document.getElementById('weight').value),blocked:document.getElementById('edgeBlocked').checked,penalty_multiplier:Number(document.getElementById('penalty').value)});invalidateRun();await refresh();say('Connection saved to PostgreSQL.')}catch(e){say(e.message,true)}}
async function removeEdge(){try{await api('/api/remove-edge',{source:document.getElementById('from').value,target:document.getElementById('to').value});invalidateRun();await refresh();say('Connection deleted.')}catch(e){say(e.message,true)}}
async function loadSample(){try{await api('/api/sample',{});invalidateRun();await refresh();say('Loaded CLRS example into PostgreSQL.')}catch(e){say(e.message,true)}}
async function run(algorithm){try{
  const r=await api('/api/run',{algorithm,start:document.getElementById('start').value,...runOptions()});
  latestResult=r;
  document.getElementById('summary').textContent=`${algorithm}: network cost ${r.total_cost}; ${r.mst_edges.length} selected edges; ${r.component_count} component(s); ${r.runtime_seconds.toFixed(6)} s. ${r.domain_cost.unit} × rate + fixed = Rs ${r.domain_cost.total}; full-mesh savings Rs ${r.full_mesh_savings.toFixed(2)}${r.is_disconnected?' — disconnected graph, minimum spanning forest':''}`;
  renderRunDetails();
  await Promise.all([refresh(),loadHistory()]);say(`${algorithm} complete; run #${r.run_id} persisted.`);
}catch(e){say(e.message,true)}}
async function compare(){try{
  const response=await api('/api/compare',{start:document.getElementById('start').value,...runOptions()});
  latestResult=response.Kruskal;
  document.getElementById('summary').textContent=`Comparison: Kruskal Rs ${response.Kruskal.domain_cost.total}, ${response.Kruskal.runtime_seconds.toFixed(6)}s; Prim Rs ${response.Prim.domain_cost.total}, ${response.Prim.runtime_seconds.toFixed(6)}s; costs ${response.costs_match?'match':'differ'}. Both runs are in PostgreSQL history.`;
  renderRunDetails();await Promise.all([refresh(),loadHistory()]);say('Algorithm comparison complete.');
}catch(e){say(e.message,true)}}
async function randomGraph(){try{
  const r=await api('/api/random',{node_count:Number(document.getElementById('randomCount').value),density:Number(document.getElementById('randomDensity').value),ensure_connected:document.getElementById('ensureConnected').checked,weight_min:1,weight_max:100});
  invalidateRun();await refresh();say(`Generated ${r.node_count} nodes and saved graph to PostgreSQL.`);
}catch(e){say(e.message,true)}}
function downloadFile(name,content,type){
  const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([content],{type}));link.download=name;link.click();URL.revokeObjectURL(link.href);
}
async function exportGraph(format){try{
  const data=await api(format==='json'?'/api/graph':'/api/export/csv');
  downloadFile(`network-graph.${format}`,format==='json'?JSON.stringify(data,null,2):data,format==='json'?'application/json':'text/csv');
  say(`Graph exported as ${format.toUpperCase()}.`);
}catch(e){say(e.message,true)}}
async function importGraph(){try{
  const file=document.getElementById('graphFile').files[0];if(!file)throw Error('Choose a JSON or CSV file first.');
  const text=await file.text();
  if(file.name.toLowerCase().endsWith('.csv'))await api('/api/graph/import-csv',{csv:text});
  else await api('/api/graph/import',{graph:JSON.parse(text)});
  invalidateRun();await refresh();say(`Imported ${file.name} into PostgreSQL.`);
}catch(e){say(e.message,true)}}
async function loadHistory(){try{
  const rows=await api('/api/history?limit=10');
  document.getElementById('history').innerHTML=rows.map(r=>`<tr><td>${esc(new Date(r.created_at).toLocaleString())}<br>${esc(r.algorithm)} #${r.id}</td><td>${Number(r.total_cost).toFixed(2)}</td><td>${r.node_count} / ${r.edge_count}</td></tr>`).join('');
}catch(e){say(e.message,true)}}
async function runBenchmark(){try{
  const rows=await api('/api/benchmark',{node_counts:[10,25,50,100],repeats:1});
  document.getElementById('benchmarkResults').textContent=rows.map(r=>`${r.node_count} nodes | Prim ${r.prim_seconds.toFixed(6)} s | Kruskal ${r.kruskal_seconds.toFixed(6)} s`).join('\n');
  say('Benchmark complete.');
}catch(e){say(e.message,true)}}
document.getElementById('graphSearch').addEventListener('input',()=>{
  renderRunDetails();
  refresh().catch(e=>say(e.message,true));
});
api('/api/health').then(()=>{document.getElementById('databaseStatus').textContent='PostgreSQL connected';loadHistory()}).catch(e=>{document.getElementById('databaseStatus').textContent='PostgreSQL unavailable';say(e.message,true)});
document.getElementById('demoLogin').addEventListener('submit',event=>{
  event.preventDefault();
  say('This sign-in form is a visual demo only; authentication is not configured.');
});
refresh().catch(e=>say(e.message,true));
</script>
</body>
</html>"""


class PlannerHandler(BaseHTTPRequestHandler):
    """HTTP API and one-page UI handler."""

    store: PostgresStore | None = None

    def log_message(self, format_string: str, *args: Any) -> None:
        print(f"[planner] {self.address_string()} {format_string % args}")

    def _send(
        self,
        status: int,
        payload: object,
        content_type: str = "application/json",
    ) -> None:
        if content_type == "application/json":
            content = json.dumps(payload).encode("utf-8")
        else:
            content = str(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def _body(self) -> dict[str, Any]:
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 10_000_000:
                raise ValueError("Request body is too large.")
            value = json.loads(self.rfile.read(size) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("Request body must be valid JSON.") from error
        if not isinstance(value, dict):
            raise ValueError("Request body must be a JSON object.")
        return value

    def _store(self) -> PostgresStore:
        store = type(self).store
        if store is None:
            raise RuntimeError("PostgreSQL is not configured.")
        return store

    def _database_error(self, error: Exception) -> None:
        print(f"[planner] Database request failed: {error}", file=sys.stderr)
        self._send(
            503,
            {
                "error": (
                    "PostgreSQL is unavailable. Start the database with "
                    "`docker compose up -d db` and retry."
                )
            },
        )

    @staticmethod
    def _result_payload(
        algorithm: str,
        graph: Graph,
        result: Any,
        store: PostgresStore,
        start_node: str | None,
        domain: str,
        cost_per_unit: float,
        fixed_cost: float,
    ) -> dict[str, object]:
        domain_cost = calculate_domain_cost(
            result.total_cost,
            domain,
            cost_per_unit,
            fixed_cost,
        )
        savings, savings_percent = savings_report(graph, result.total_cost)
        run_id = store.record_run(algorithm, graph, result, start_node)
        return {
            "run_id": run_id,
            "algorithm": algorithm,
            "mst_edges": [
                {
                    "source": edge.source,
                    "target": edge.target,
                    "weight": edge.effective_weight,
                }
                for edge in result.mst_edges
            ],
            "total_cost": result.total_cost,
            "component_count": result.component_count,
            "is_disconnected": result.is_disconnected,
            "runtime_seconds": result.stats.runtime_seconds,
            "stats": asdict(result.stats),
            "domain_cost": asdict(domain_cost),
            "full_mesh_savings": savings,
            "full_mesh_savings_percent": savings_percent,
            "steps": [step.as_dict() for step in result.steps],
        }

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/":
                self._send(200, PAGE, "text/html")
            elif parsed.path == "/api/health":
                self._store().ping()
                self._send(200, {"database": "connected"})
            elif parsed.path == "/api/graph":
                self._send(200, graph_to_dict(self._store().load_graph()))
            elif parsed.path == "/api/export/csv":
                self._send(
                    200,
                    graph_to_csv(self._store().load_graph()),
                    "text/csv",
                )
            elif parsed.path == "/api/history":
                values = parse_qs(parsed.query).get("limit", ["20"])
                self._send(200, self._store().recent_runs(int(values[0])))
            else:
                self._send(404, {"error": "Not found."})
        except (ValueError, TypeError) as error:
            self._send(400, {"error": str(error)})
        except (psycopg.Error, RuntimeError) as error:
            self._database_error(error)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            body = self._body()
            store = self._store()
            if path == "/api/node":
                graph = store.load_graph()
                graph.add_node(
                    Node(
                        str(body["name"]),
                        float(body.get("x", 0)),
                        float(body.get("y", 0)),
                    )
                )
                store.save_graph(graph)
                self._send(201, {"ok": True})
            elif path == "/api/edge":
                graph = store.load_graph()
                edge = graph.add_edge(
                    str(body["source"]),
                    str(body["target"]),
                    float(body["weight"]),
                    bool(body.get("blocked", False)),
                    float(body.get("penalty_multiplier", 1)),
                )
                store.save_graph(graph)
                self._send(
                    201,
                    {"ok": True, "weight": edge.effective_weight},
                )
            elif path == "/api/remove-node":
                graph = store.load_graph()
                graph.remove_node(str(body["name"]))
                store.save_graph(graph)
                self._send(200, {"ok": True})
            elif path == "/api/remove-edge":
                graph = store.load_graph()
                graph.remove_edge(str(body["source"]), str(body["target"]))
                store.save_graph(graph)
                self._send(200, {"ok": True})
            elif path == "/api/sample":
                sample = Path(__file__).parent / "data" / "samples" / "clrs.json"
                store.save_graph(load_json(sample))
                self._send(200, {"ok": True})
            elif path == "/api/graph/import":
                graph = graph_from_dict(body.get("graph"))
                store.save_graph(graph)
                self._send(200, {"ok": True})
            elif path == "/api/graph/import-csv":
                csv_content = body.get("csv")
                if not isinstance(csv_content, str):
                    raise ValueError("CSV import must provide text content.")
                store.save_graph(graph_from_csv(csv_content))
                self._send(200, {"ok": True})
            elif path == "/api/random":
                node_count = int(body.get("node_count", 10))
                if not 1 <= node_count <= 500:
                    raise ValueError("Random graph size must be from 1 to 500 nodes.")
                graph = generate_random_graph(
                    node_count=node_count,
                    density=float(body.get("density", 0.3)),
                    weight_range=(
                        float(body.get("weight_min", 1)),
                        float(body.get("weight_max", 100)),
                    ),
                    ensure_connected=bool(body.get("ensure_connected", True)),
                    seed=body.get("seed"),
                )
                store.save_graph(graph)
                self._send(200, {"ok": True, "node_count": graph.node_count})
            elif path == "/api/run":
                graph = store.load_graph()
                algorithm = str(body.get("algorithm", "")).lower()
                if algorithm == "kruskal":
                    result = Kruskal().run(graph)
                    display_algorithm = "Kruskal"
                elif algorithm == "prim":
                    result = Prim().run(graph, body.get("start") or None)
                    display_algorithm = "Prim"
                else:
                    self._send(400, {"error": "Algorithm must be Prim or Kruskal."})
                    return
                self._send(
                    200,
                    self._result_payload(
                        display_algorithm,
                        graph,
                        result,
                        store,
                        body.get("start") or None,
                        str(body.get("domain", "cable")),
                        float(body.get("cost_per_unit", 100)),
                        float(body.get("fixed_cost", 0)),
                    ),
                )
            elif path == "/api/compare":
                graph = store.load_graph()
                start = body.get("start") or None
                domain = str(body.get("domain", "cable"))
                rate = float(body.get("cost_per_unit", 100))
                fixed_cost = float(body.get("fixed_cost", 0))
                results = {
                    "Kruskal": Kruskal().run(graph),
                    "Prim": Prim().run(graph, start),
                }
                response = {
                    name: self._result_payload(
                        name, graph, result, store, start, domain, rate, fixed_cost
                    )
                    for name, result in results.items()
                }
                response["costs_match"] = abs(
                    results["Kruskal"].total_cost - results["Prim"].total_cost
                ) < 1e-9
                self._send(200, response)
            elif path == "/api/benchmark":
                counts = body.get("node_counts", [10, 25, 50])
                if (
                    not isinstance(counts, list)
                    or not counts
                    or any(not isinstance(value, int) or not 1 <= value <= 500 for value in counts)
                ):
                    raise ValueError("Benchmark node counts must be between 1 and 500.")
                rows = benchmark_node_counts(counts, int(body.get("repeats", 1)))
                self._send(200, [asdict(row) for row in rows])
            else:
                self._send(404, {"error": "Not found."})
        except (KeyError, TypeError, ValueError) as error:
            self._send(400, {"error": str(error)})
        except (psycopg.Error, RuntimeError) as error:
            self._database_error(error)


def main() -> None:
    """Initialize PostgreSQL then serve the browser UI on loopback only."""
    store = PostgresStore(os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL))
    try:
        store.initialize()
        sample = Path(__file__).parent / "data" / "samples" / "clrs.json"
        store.seed_graph_if_uninitialized(load_json(sample))
    except psycopg.Error as error:
        print(
            "PostgreSQL is unavailable. Start it with `docker compose up -d db` "
            f"and retry. Details: {error}",
            file=sys.stderr,
        )
        raise SystemExit(1) from error
    PlannerHandler.store = store
    server = ThreadingHTTPServer((HOST, PORT), PlannerHandler)
    print(f"Network Cable / Road Planner available at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local planner.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
