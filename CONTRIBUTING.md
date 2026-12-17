# Contributing to AgentTest

Thank you for your interest in contributing to AgentTest! We welcome contributions from the community.

## How to Contribute

### Reporting Bugs

If you find a bug, please open an issue on GitHub with:

- A clear description of the bug
- Steps to reproduce the issue
- Expected behavior
- Actual behavior
- Your environment (Python version, OS, etc.)

### Suggesting Features

If you have a feature suggestion, please open an issue on GitHub with:

- A clear description of the feature
- Use cases and benefits
- Any relevant examples or mockups

### Code Contributions

1. **Fork the repository**
   ```bash
   git clone https://github.com/yourusername/agenttest.git
   cd agenttest
   ```

2. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

3. **Make your changes**
   - Follow the existing code style
   - Add tests for new functionality
   - Update documentation as needed

4. **Run tests**
   ```bash
   pip install -e .[dev]
   pytest
   ```

5. **Commit your changes**
   ```bash
   git add .
   git commit -m "Add your feature description"
   ```

6. **Push to your fork**
   ```bash
   git push origin feature/your-feature-name
   ```

7. **Open a Pull Request**
   - Provide a clear description of your changes
   - Link to any related issues
   - Ensure all tests pass

## Code Style

- Follow PEP 8 guidelines
- Use type hints where appropriate
- Write clear, concise docstrings
- Add comments for complex logic

## Testing

- Write unit tests for new functionality
- Ensure all tests pass before submitting
- Add integration tests for new integrations

## Documentation

- Update README.md if needed
- Add examples for new features
- Update API documentation

## License

By contributing to AgentTest, you agree that your contributions will be licensed under the MIT License.

## Questions?

If you have any questions, feel free to open an issue or contact us at hello@agenttest.dev.

Thank you for contributing to AgentTest!
