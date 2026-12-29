import { mount } from 'svelte';
import './app.css';
import App from './App.svelte';

const target = /** @type {HTMLElement} */ (document.getElementById('app'));
mount(App, { target });
