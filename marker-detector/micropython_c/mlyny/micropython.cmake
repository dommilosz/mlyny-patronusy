add_library(usermod_mlyny INTERFACE)

target_sources(usermod_mlyny INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/mlyny.c
)

target_include_directories(usermod_mlyny INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
)

target_link_libraries(usermod INTERFACE usermod_mlyny)
