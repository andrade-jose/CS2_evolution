import { AlertTriangle, ArrowLeft } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode } from "react";

interface ErrorBoundaryProps {
  children: ReactNode;
  resetKey?: string | number;
  onBackToMatches?: () => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || "Erro inesperado ao renderizar esta visualização.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("[ErrorBoundary] falha de renderização:", error, info);
  }

  componentDidUpdate(prevProps: ErrorBoundaryProps) {
    if (this.state.hasError && prevProps.resetKey !== this.props.resetKey) {
      this.setState({ hasError: false, message: "" });
    }
  }

  private handleBack = () => {
    this.setState({ hasError: false, message: "" });
    this.props.onBackToMatches?.();
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="hud-panel rounded-lg border border-red-500/40 p-8 text-center">
          <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-[#e5a93c]" />
          <h2 className="text-lg font-bold text-stone-100">
            Não foi possível exibir esta tela
          </h2>
          <p className="mx-auto mt-1 max-w-xl text-xs text-stone-300">
            {this.state.message}
          </p>
          <button
            type="button"
            onClick={this.handleBack}
            className="mt-4 inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3.5 py-1.5 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Voltar para Partidas
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
