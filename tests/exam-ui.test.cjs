// Run with node --test tests/exam-ui.test.cjs (no browser dependencies).
const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const flush = () => new Promise(resolve => setImmediate(resolve));

function setup() {
    const nodes = {};
    function node(id) {
        return nodes[id] ??= {
            value: '', dataset: {}, classList: {toggle(){}, remove(){}, add(){}, contains(){return false;}},
            setAttribute(){}, addEventListener(k, fn){ this[k] = fn; },
        };
    }
    const document = Object.assign(node('doc'), {getElementById: node});
    const window = Object.assign(node('window'), {matchMedia: () => node('query')});
    return {node, document, window};
}

test('return to the list waits for the server and keeps an unconfirmed edit on screen', async () => {
    const {node, document, window} = setup();
    const visits = [];
    window.location = {assign(url) { visits.push(url); }};
    node('page').dataset = {answerId:'1'};
    node('question').dataset = {answerId:'1'};
    node('return-to-list').dataset.url = '/testee/exam/list/4';
    node('pause-answering').focus = () => {};
    document.body = node('body');
    document.querySelector = () => node('page');
    document.querySelectorAll = selector => selector === '.answer-option' ? [] : [node('question')];
    let respond;
    const fetch = () => new Promise(resolve => { respond = resolve; });
    vm.runInNewContext(readFileSync('static/javascript/testee/answering.js','utf8'), {
        document, window, FormData: class extends Map { constructor() { super(); } },
        fetch, performance:{now:()=>0},
        AbortController, setTimeout, clearTimeout, clearInterval,
    });
    node('selected-answer').value = '2';
    const leave = node('return-to-list');
    const failed = leave.click();
    assert.equal(leave.disabled, true);
    assert.deepEqual(visits, []);
    respond({ok:false});
    await failed;
    assert.deepEqual(visits, []);
    assert.match(node('save-status').textContent, /未確認儲存/);
    const retry = leave.click();
    assert.deepEqual(visits, []);
    respond({ok:true, json:async()=>({saved:2})});
    await retry;
    assert.deepEqual(visits, ['/testee/exam/list/4']);
});

test('fast reselection is serialized and deadline settles only acknowledged choices', async () => {
    const {node, document, window} = setup();
    const calls = [], submitted = [];
    let tick, elapsed = 0, release;
    node('page').dataset = {answerId:'1', deadline:'server', remainingMs:'10000', submitUrl:'/end'};
    node('question').dataset = {answerId:'1'};
    node('answer-form').action = '/save';
    node('post-action').submit = () => submitted.push('end');
    const buttons = ['1','2'].map(value => Object.assign(node(value), {dataset:{answerValue:value}}));
    document.querySelector = () => node('page');
    document.querySelectorAll = s => s === '.answer-option' ? buttons : [node('question')];
    window.setInterval = (fn, period) => { if (period === 1000) tick = fn; };
    class FormData extends Map {
        constructor() { super(); this.set('answer', node('selected-answer').value); }
    }
    async function fetch(url, options) {
        if (url.endsWith('?clock=1')) return {ok:true, json:async()=>({remaining:10000})};
        const body = options.body;
        calls.push([body.get('autosave'), body.get('answer'), body.get('expected')]);
        if (calls.length === 1) await new Promise(resolve => { release = resolve; });
        return {ok:true, json:async()=>({saved:Number(body.get('answer')),remaining:10000-elapsed})};
    }
    vm.runInNewContext(readFileSync('static/javascript/testee/answering.js','utf8'), {
        document, window, FormData, fetch, performance:{now:()=>elapsed},
        AbortController, setTimeout, clearTimeout, clearInterval,
        Date:{now:()=>{throw Error('must not use device clock');}},
    });
    buttons[0].click();
    buttons[1].click();
    assert.equal(calls.length, 1);
    release();
    await flush();
    assert.deepEqual(calls,[['1','1','-1'],['1','2','1']]);
    assert.equal(node('save-status').textContent,'已儲存');
    elapsed = 9000;
    tick();
    assert.equal(submitted.length,0);
    elapsed = 10000;
    tick();
    await flush();
    assert.deepEqual(submitted,['end']);
});

test('disabled levels, per-type quotas, and random mode follow available counts', () => {
    const {node, document, window} = setup();
    const select = values => ({
        value:'', options:values.map(value=>({value})),
        get selectedOptions(){return this.options.filter(o=>o.value===this.value);}
    });
    const number = select(['10','20','30','50','100']);
    const level = select(['10','20','30']);
    const mode = {value:'custom'};
    const types = [{value:'3'}];
    const form = node('practice-form');
    form.elements = {question_num:number,question_level:level,practice_mode:mode};
    node('custom-filters').querySelectorAll = () => types;
    node('pool-info').dataset.pools = JSON.stringify({levels:{1:{3:80},2:{},3:{3:4,4:4,5:6}},total:94});
    vm.runInNewContext(readFileSync('static/javascript/practice/select.js','utf8'),{document,window});
    assert.deepEqual(level.options.map(o=>o.disabled),[false,true,true]);
    types.push({value:'4'},{value:'5'});
    form.change();
    assert.equal(level.options[2].disabled,false);
    level.value='30';
    form.change();
    assert.deepEqual(number.options.map(o=>o.disabled),[false,true,true,true,true]);
    mode.value='random';
    form.change();
    assert.equal(number.value,'10');
    assert.deepEqual(number.options.map(o=>o.disabled),[false,false,false,false,true]);
});
