python3 = find_program('python3', required: false)

if python3.found()
  test('on-demand-dirs',
    python3,
    args: [
      files('test-on-demand.py'),
      xdg_user_dirs_update,
      xdg_user_dir,
      meson.project_source_root() / 'data' / 'user-dirs.defaults',
    ],
  )
endif
