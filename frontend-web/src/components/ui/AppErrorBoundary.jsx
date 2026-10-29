import { Component } from 'react';
import PageRecovery from './PageRecovery';

export default class AppErrorBoundary extends Component {
  state = { failed: false, error: null };
  static getDerivedStateFromError(error) { return { failed: true, error }; }
  render() {
    return this.state.failed ? <PageRecovery error={this.state.error} fullPage onReload={this.props.onReload} /> : this.props.children;
  }
}
